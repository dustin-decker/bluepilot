"""BluePilot (bp-exp): the 7.1 angle strategy, driven offline.

Builds BluePilot's own lateral angle strategy (opendbc.bluepilot_lateral.classic) the way the car controller does,
without CAN, sockets or a panda: the replay and simulation tools feed it logged or synthetic frames. Its settings come
from a ParamStore, as the host publishes them; the auto-calibration gets a real Params under a throwaway
OpenpilotPrefix, so every write is type-checked as on a device and nothing reaches the device's own params.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

from opendbc.bluepilot_lateral.classic.controller import InputTracker, SharedLateralState
from opendbc.bluepilot_lateral.classic.lateral_angle_ext import ANGLE_SETTINGS, LateralAngleExt
from opendbc.bluepilot_lateral.host_types import LateralInputs
from opendbc.bluepilot_lateral.params.param_store import ParamStore
from opendbc.car.ford.interface import CarInterface
from openpilot.common.params import Params
from openpilot.common.prefix import OpenpilotPrefix

STEER_STEP = 5  # the strategy runs every 5th 100 Hz frame (CarControllerParams.STEER_STEP); settings are read every frame
MODEL_POINTS = 33
SETTING_KEYS = tuple(key for _, key in ANGLE_SETTINGS)


def make_angle_ext(fingerprint: str, safety_param: int = 0) -> LateralAngleExt:
  """The angle strategy for a Ford platform, as BluePilotLateral builds it (fresh tracker and shared state)."""
  CP = CarInterface.get_non_essential_params(fingerprint)
  return LateralAngleExt(CP, InputTracker(CP, safety_param), SharedLateralState())


def settings_store(values: Mapping[str, Any]) -> ParamStore:
  """The angle settings as the host publishes them: text values, booleans as "1"/"0"."""
  def text(value: Any) -> str:
    return ("1" if value else "0") if isinstance(value, bool) else str(value)
  return ParamStore([(key, text(value)) for key, value in values.items()])


def settings_from_params(params: Params) -> ParamStore:
  """The angle settings as currently stored in params (what the auto-calibration's nudges move)."""
  values = {}
  for key in SETTING_KEYS:
    value = params.get(key)
    if value is not None:
      values[key] = value
  return settings_store(values)


@contextmanager
def scratch_params(values: Mapping[str, Any]) -> Iterator[Params]:
  """A real Params in a throwaway prefix, seeded with values; removed on exit."""
  with OpenpilotPrefix():
    params = Params()
    for key, value in values.items():
      if isinstance(value, bool):  # blocking: the first read must see the seeds
        params.put_bool(key, value, block=True)
      else:
        params.put(key, value, block=True)
    yield params


def straight_inputs(path_yaw_rate: float = 0.0, lateral_delay: float = 0.33, estimated: bool = True,
                    steer_ratio: float = 15.0) -> LateralInputs:
  """A complete LateralInputs frame: a constant path yaw rate, centered lanes, learned parameters."""
  xs = [float(i * 3) for i in range(MODEL_POINTS)]
  return LateralInputs(
    valid=True,
    pathYawRate=[path_yaw_rate] * MODEL_POINTS,
    pathX=xs, pathY=[0.0] * MODEL_POINTS,
    laneLineLeftX=xs, laneLineLeftY=[-1.8] * MODEL_POINTS,
    laneLineRightX=xs, laneLineRightY=[1.8] * MODEL_POINTS,
    laneLineProbs=[0.9] * 4, laneLineStds=[0.1] * 4,
    steerRatio=steer_ratio, stiffnessFactor=1.0, roll=0.0, angleOffsetDeg=0.0,
    lateralDelay=lateral_delay, lateralDelayEstimated=estimated,
  )
