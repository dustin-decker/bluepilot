#!/usr/bin/env python3
"""Read-only counterfactual replay of the 7.1 angle strategy with the auto-calibration armed (bp-exp).

Feeds local rlogs to the angle strategy (bluepilot/tools/angle_harness.py): carState, carControl and the logged
CarControlSP.lateralInputs, as the car controller would have seen them. No sockets, CAN output or device Params are
touched (the calibration writes to a throwaway prefix). The route was driven by whatever controller was on the car, so
the response it logged belongs to that controller: the fitted factors are not a calibration and this is not a
closed-loop validation. Use it to check that the strategy and the calibration's admission path run cleanly and to see
where samples were rejected.

  bluepilot/tools/replay_angle_autocal.py <rlog> [<rlog> ...] [--strength 1.0] [--rough-rms-max X] [--long-accel-max X]
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from opendbc.bluepilot_lateral.classic import angle_autocal
from opendbc.bluepilot_lateral.classic.angle_autocal import MAX_LAT_ACCEL, MIN_KAPPA, MIN_SPEED, TORQUE_GUARD_NM, speed_alpha
from opendbc.bluepilot_lateral.classic.angle_autocal_controller import AutoCalController
from openpilot.bluepilot.tools.angle_harness import STEER_STEP, make_angle_ext, scratch_params, settings_from_params

SERVICES = ('carParams', 'carParamsSP', 'carState', 'carControl', 'carControlSP', 'controllerStateBP')
STALE_NS = 500_000_000  # an input older than this at a carControl frame breaks continuity
GAP_NS = 100_000_000    # as does a gap this long between strategy frames
FRAME_NS = 49_000_000   # the strategy runs at 20 Hz: skip carControl frames closer than this


def observe_feed(controller: AutoCalController, counts: Counter[str]) -> None:
  """Count why frames were or weren't admitted, around the real admission path, without changing its decisions."""
  feed = controller.feed
  wrapped: list[Any] = []  # the pipeline whose estimator is instrumented (a reset or re-arm builds a new one)

  def observed(frame: Any, delay_estimated: bool) -> None:
    pipeline = controller.pipeline
    if pipeline is not None and not any(p is pipeline for p in wrapped):
      wrapped[:] = [pipeline]
      add_sample = pipeline.est.add_sample

      def observed_sample(v: float, k: float, measured: float, gain: float, weight: float = 1.0) -> bool:
        accepted = add_sample(v, k, measured, gain, weight)
        counts['estimator_attempts'] += 1
        if accepted:
          counts['accepted_low' if speed_alpha(v) < 0.5 else 'accepted_high'] += 1
          counts['accepted_positive' if k > 0 else 'accepted_negative'] += 1
        return accepted
      pipeline.est.add_sample = observed_sample
    counts['feed_frames'] += 1
    counts['feed_delay_not_estimated'] += int(not delay_estimated)
    counts['feed_small_command'] += int(abs(frame.kappa_cmd) < MIN_KAPPA)
    counts['feed_low_speed'] += int(frame.v_ego < MIN_SPEED)
    counts['feed_excess_lateral_accel'] += int(abs(frame.kappa_cmd) * frame.v_ego ** 2 > MAX_LAT_ACCEL)
    counts['feed_grip'] += int(frame.steering_pressed or abs(frame.driver_torque) > TORQUE_GUARD_NM)
    counts['feed_saturated'] += int(frame.saturated)
    counts['feed_opposite_sign'] += int(frame.kappa_cmd * frame.kappa_meas <= 0)
    feed(frame, delay_estimated)

  controller.feed = observed


def replay(paths: list[str], strength: float = 1.0, rough_rms_max: float | None = None,
           long_accel_max: float | None = None) -> dict[str, Any]:
  """Offline quality limits apply to this run only and are restored afterwards, whatever happens."""
  limits: dict[str, float] = {}
  if rough_rms_max is not None:
    limits['ROUGH_RMS_MAX'] = rough_rms_max
  if long_accel_max is not None:
    limits['MAX_LONG_ACCEL'] = long_accel_max
  if any(not math.isfinite(value) or value <= 0 for value in limits.values()):
    raise ValueError('Quality limits must be finite and positive')
  limits_for_patch: Any = limits  # unittest.mock's keyword patch surface is dynamic
  with patch.multiple(angle_autocal, **limits_for_patch) if limits else nullcontext():
    return _replay(paths, strength)


def _messages(paths: list[str]) -> Iterator[Any]:
  from openpilot.tools.lib.logreader import LogReader
  for path in paths:
    if not Path(path).is_file():
      raise ValueError(f'Expected a local rlog file: {path}')
    yield from LogReader(path, sort_by_time=True)


def _replay(paths: list[str], strength: float) -> dict[str, Any]:
  seeds = {'FordAngleAutoCal': True, 'FordAngleAutoCalLock': False, 'FordAngleSmoothing': True,
           'FordAngleSmoothStrength': strength, 'FordLowSpeedFactor_ang': 1.0, 'FordHighSpeedFactor_ang': 1.0}
  with scratch_params(seeds) as params:
    return _run(_messages(paths), params)


def _run(messages: Iterable[Any], params: Any) -> dict[str, Any]:
  latest: dict[str, Any] = {}
  stamps: dict[str, int] = {}
  counts: Counter[str] = Counter()
  ext: Any = None
  last: int | None = None
  reset_needed = False
  for msg in messages:
    name = msg.which()
    if name not in SERVICES:
      continue
    if not msg.valid and name not in ('carParams', 'carParamsSP'):
      counts['invalid_' + name] += 1
      latest.pop(name, None)
      reset_needed = reset_needed or name in ('carState', 'carControl', 'carControlSP')
      continue
    latest[name], stamps[name] = getattr(msg, name), msg.logMonoTime
    if name != 'carControl' or not all(k in latest for k in ('carParams', 'carState', 'carControlSP')):
      continue
    if last is not None and msg.logMonoTime - last < FRAME_NS:
      continue
    if ext is None:
      safety_param = int(latest['carParamsSP'].safetyParam) if 'carParamsSP' in latest else 0
      ext = make_angle_ext(str(latest['carParams'].carFingerprint), safety_param)
      ext.attach_autocal_store(params)
      observe_feed(ext.autocal_ctl, counts)
    if (last is not None and msg.logMonoTime - last > GAP_NS) or any(
        msg.logMonoTime - stamps[k] > STALE_NS for k in ('carState', 'carControlSP')):
      ext.autocal_ctl.idle()
      reset_needed = True
      counts['gaps_or_stale'] += 1
      last = msg.logMonoTime
      continue
    last = msg.logMonoTime
    ext.inputs.update(latest['carControlSP'].lateralInputs)
    lateral = latest['controllerStateBP'].lateral if 'controllerStateBP' in latest else None
    cs = SimpleNamespace(out=latest['carState'], lat_ctl_lim_stat=max(int(lateral.pscmLimit), 0) if lateral is not None else 0)
    # production reads the settings every 100 Hz frame and runs the strategy every STEER_STEP frames
    for _ in range(STEER_STEP):
      ext.update_angle_params(settings_from_params(params))
    CC = latest['carControl']
    if reset_needed:
      ext.update_angle_strategy(SimpleNamespace(latActive=False), cs, CC.actuators)
      reset_needed = False
      counts['discontinuity_resets'] += 1
    result = ext.update_angle_strategy(CC, cs, CC.actuators)
    if not all(math.isfinite(getattr(result, key)) for key in ('apply_curvature', 'path_angle', 'path_offset', 'curvature_rate')):
      raise AssertionError('non-finite strategy output')
    if abs(result.path_angle) > 0.5:
      raise AssertionError(f'path angle out of range: {result.path_angle}')
    counts['frames'] += 1
    counts['armed_frames'] += int(ext.autocal_ctl.enabled)
    counts['delay_estimated_frames'] += int(ext.inputs.lateral_delay_estimated)
    if 'controllerStateBP' in latest:
      counts['recorded_mode_' + str(latest['controllerStateBP'].activeLateralMode)] += 1
    counts['lat_active'] += int(CC.latActive)
    counts['rate_limited'] += int(ext.bp_angle_rate_limited)
    counts['deviation_limited'] += int(ext.shared.bp_curvature_deviation_limited)
    counts['human_paused'] += int(ext.angle_human_turn_active)
  if counts['frames'] == 0:
    raise ValueError('No replayable frames (needs carParams, carState, carControl and carControlSP.lateralInputs)')
  error = params.get('FordAngleAutoCalError')
  if error:
    raise RuntimeError(f'auto-calibration error: {error}')
  result_dict: dict[str, Any] = dict(counts)
  pipeline = ext.autocal_ctl.pipeline
  result_dict['counterfactual_admitted_samples'] = pipeline.est.n if pipeline else 0
  if pipeline:
    result_dict['quality_rejections'] = pipeline.quality.counters
    result_dict['evidence_low_s'] = round(pipeline.est.weight_low, 3)
    result_dict['evidence_high_s'] = round(pipeline.est.weight_high, 3)
    result_dict['simulated_nudges'] = pipeline.nudges
  result_dict['events'] = json.loads(ext.autocal_ctl.events_json)['events'] if ext.autocal_ctl.events_json else []
  return result_dict


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument('rlogs', nargs='+')
  parser.add_argument('--strength', type=float, default=1.0, help='FordAngleSmoothStrength for the run (menu units)')
  parser.add_argument('--rough-rms-max', type=float, help='offline only: rough-road rejection limit (1/m)')
  parser.add_argument('--long-accel-max', type=float, help='offline only: maximum |aEgo| (m/s^2)')
  args = parser.parse_args()
  print(json.dumps(replay(args.rlogs, args.strength, args.rough_rms_max, args.long_accel_max), sort_keys=True))


if __name__ == '__main__':
  main()
