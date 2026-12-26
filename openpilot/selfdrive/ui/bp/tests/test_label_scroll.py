"""Scrolling labels move at the same speed whatever the UI's frame rate (sunnypilot #1967).

Before the fix a label scrolled 0.8 / 60 * fps px per frame: right at 60 FPS (48 px/s), but nine times slower on a
comma 3X running its UI at 20 FPS.
"""
import unittest

from openpilot.system.ui.widgets import label


class TestLabelScroll(unittest.TestCase):
  def test_speed_is_independent_of_target_fps(self) -> None:
    for fps in (10, 20, 30, 60, 120):
      with self.subTest(fps=fps):
        self.assertAlmostEqual(label.scroll_step_px(fps) * fps, 48.0)

  def test_matches_the_stock_step_at_60_fps(self) -> None:
    self.assertAlmostEqual(label.scroll_step_px(60), 0.8 / 60. * 60)

  def test_a_zero_frame_rate_does_not_divide_by_zero(self) -> None:
    self.assertEqual(label.scroll_step_px(0), label.SCROLL_SPEED_PX_S)


if __name__ == "__main__":
  unittest.main()
