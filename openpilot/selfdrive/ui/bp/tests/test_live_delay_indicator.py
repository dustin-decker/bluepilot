"""BluePilot (bp-exp, PR #175): the onroad steering-lag calibration icon shows until lagd has an estimate, green once
the car is fast enough for lagd to collect."""
import unittest
from types import SimpleNamespace
from typing import Any

from openpilot.cereal import log, messaging
from openpilot.selfdrive.locationd.lagd import MIN_VEGO
from openpilot.selfdrive.ui.bp.lib.live_delay_indicator import ACTIVE, IDLE, indicator_color

Status = log.LateralDelay.Status


class _SM(dict):
  def __init__(self, status: Any, v_ego: float, valid: bool = True) -> None:
    super().__init__(lateralDelay=SimpleNamespace(status=status), carState=SimpleNamespace(vEgo=v_ego))
    self.valid = {'lateralDelay': valid}


class TestLiveDelayIndicator(unittest.TestCase):
  def test_hidden_once_estimated(self) -> None:
    self.assertIsNone(indicator_color(_SM(Status.estimated, MIN_VEGO + 5)))

  def test_hidden_without_a_valid_lateral_delay(self) -> None:
    self.assertIsNone(indicator_color(_SM(Status.unestimated, MIN_VEGO + 5, valid=False)))

  def test_idle_below_the_speed_gate_and_active_above(self) -> None:
    for status in (Status.unestimated, Status.invalid):
      with self.subTest(status=status):
        self.assertEqual(indicator_color(_SM(status, MIN_VEGO - 0.1)), IDLE)
        self.assertEqual(indicator_color(_SM(status, MIN_VEGO)), ACTIVE)

  def test_reads_a_logged_lateral_delay(self) -> None:
    msg = messaging.new_message('lateralDelay')
    for status, expected in (('estimated', None), ('unestimated', ACTIVE)):
      with self.subTest(status=status):
        msg.lateralDelay.status = status
        sm = _SM(Status.unestimated, MIN_VEGO + 1)
        sm['lateralDelay'] = msg.as_reader().lateralDelay
        self.assertEqual(indicator_color(sm), expected)


if __name__ == "__main__":
  unittest.main()
