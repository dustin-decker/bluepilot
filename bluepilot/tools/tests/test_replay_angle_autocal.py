"""BluePilot (bp-exp): the 7.1 counterfactual replay runs the angle strategy and the armed calibration on logged
frames, counts without changing admission, and keeps offline quality limits to its own run."""
import math
import unittest
from collections import Counter
from collections.abc import Iterator
from typing import Any
from unittest import mock

from opendbc.bluepilot_lateral.classic import angle_autocal
from opendbc.bluepilot_lateral.classic.angle_autocal_controller import AutoCalController
from openpilot.bluepilot.tools import replay_angle_autocal as replay
from openpilot.bluepilot.tools.angle_harness import scratch_params, straight_inputs
from openpilot.cereal import messaging

V = 20.0
KAPPA = 0.003  # a steady curve the car follows exactly


def _log(frames: int) -> Iterator[Any]:
  """carParams, carParamsSP, then 20 Hz carState / carControlSP / carControl, with yaw matching the command."""
  t = 1_000_000_000
  cp = messaging.new_message('carParams')
  cp.carParams.carFingerprint = 'FORD_EXPLORER_MK6'
  cp.logMonoTime = t
  yield cp.as_reader()
  cp_sp = messaging.new_message('carParamsSP')
  cp_sp.logMonoTime = t
  yield cp_sp.as_reader()
  li = straight_inputs(KAPPA * V)
  for _ in range(frames):
    t += 50_000_000
    cs = messaging.new_message('carState', valid=True)
    cs.carState.vEgo = cs.carState.vEgoRaw = V
    cs.carState.yawRate = -KAPPA * V
    for wheel in ('fl', 'fr', 'rl', 'rr'):
      setattr(cs.carState.wheelSpeeds, wheel, V)
    cs.logMonoTime = t
    yield cs.as_reader()
    cc_sp = messaging.new_message('carControlSP', valid=True)
    for field, value in vars(li).items():
      setattr(cc_sp.carControlSP.lateralInputs, field, value)
    cc_sp.logMonoTime = t
    yield cc_sp.as_reader()
    cc = messaging.new_message('carControl', valid=True)
    cc.carControl.latActive = True
    cc.carControl.actuators.curvature = KAPPA
    cc.logMonoTime = t
    yield cc.as_reader()


def _seeds() -> dict[str, Any]:
  return {'FordAngleAutoCal': True, 'FordAngleAutoCalLock': False, 'FordLowSpeedFactor_ang': 1.0, 'FordHighSpeedFactor_ang': 1.0}


class TestReplay(unittest.TestCase):
  def test_replays_logged_frames_with_the_calibration_armed(self) -> None:
    with scratch_params(_seeds()) as params:
      result = replay._run(_log(600), params)
    self.assertEqual(result['frames'], 600)
    self.assertEqual(result['armed_frames'], 600)
    self.assertEqual(result['delay_estimated_frames'], 600)
    self.assertEqual(result['lat_active'], 600)
    self.assertGreater(result['feed_frames'], 0)
    self.assertTrue(any(e['kind'] == 'arm' for e in result['events']))

  def test_no_replayable_frames_is_an_error(self) -> None:
    with scratch_params(_seeds()) as params, self.assertRaisesRegex(ValueError, 'No replayable frames'):
      replay._run(iter(()), params)

  def test_observer_does_not_change_admission_or_persistence(self) -> None:
    controllers, stores = [], []
    with scratch_params(_seeds()) as params:
      for _ in range(2):
        ctl = AutoCalController(0.05)
        ctl.poll_params(params, 1., 1., 1.05)
        controllers.append(ctl)
      counts: Counter[str] = Counter()
      replay.observe_feed(controllers[1], counts)
      for _ in range(600):
        frame = angle_autocal.Frame(v_ego=V, kappa_cmd=KAPPA, kappa_meas=KAPPA, steering_pressed=False,
                                    angle_rate_limited=False, deviation_limited=False, saturated=False, driver_torque=0.,
                                    a_ego=0., ws_spread=0., low_factor=1., high_factor=1., lateral_delay=0.33)
        for ctl in controllers:
          ctl.feed(frame, True)
      stores.append(params.get('FordAngleAutoCalState'))
    a, b = (c.pipeline for c in controllers)
    self.assertIsNotNone(a)
    self.assertIsNotNone(b)
    self.assertEqual(a.to_dict(), b.to_dict())
    self.assertEqual(counts['feed_frames'], 600)
    self.assertEqual(counts['accepted_low'] + counts['accepted_high'], b.est.n)
    self.assertGreater(b.est.n, 0)


class TestQualityLimits(unittest.TestCase):
  def test_limits_are_validated_and_restored(self) -> None:
    original = angle_autocal.ROUGH_RMS_MAX, angle_autocal.MAX_LONG_ACCEL
    for value in (0, -1, float('nan'), float('inf')):
      for argument in ('rough_rms_max', 'long_accel_max'):
        with self.subTest(value=value, argument=argument), self.assertRaisesRegex(ValueError, 'finite and positive'):
          replay.replay([], **{argument: value})

    def fail(*args: object) -> None:
      self.assertEqual((angle_autocal.ROUGH_RMS_MAX, angle_autocal.MAX_LONG_ACCEL), (0.003, 3.0))
      raise RuntimeError('replay failed')
    with mock.patch.object(replay, '_replay', fail), self.assertRaisesRegex(RuntimeError, 'replay failed'):
      replay.replay([], rough_rms_max=0.003, long_accel_max=3.0)
    self.assertEqual((angle_autocal.ROUGH_RMS_MAX, angle_autocal.MAX_LONG_ACCEL), original)
    self.assertTrue(all(math.isfinite(v) for v in original))


if __name__ == '__main__':
  unittest.main()
