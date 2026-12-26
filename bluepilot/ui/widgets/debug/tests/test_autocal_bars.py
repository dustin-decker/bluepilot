"""Battery-gauge fill logic (bluepilot/ui/widgets/debug/autocal_bars.band_fill).

Regression for the 'fills full then un-fills' bug: the fill is now one monotonic
progress-toward-calibrated metric, and a calibrated ('good') band latches full.
"""
import unittest

from openpilot.bluepilot.ui.widgets.debug.autocal_bars import AutoCalBars, band_fill, _COLLECT_TOP, _VERIFY_TOP


class TestCollectNeverReadsFull(unittest.TestCase):
  def test_collect_never_reads_full(self) -> None:
    # Evidence alone must top out below full — the old bug filled to 1.0 on evidence, then
    # dropped when the phase moved on.
    fill, full = band_fill({"ph": "collect", "w": 100, "need": 10}, False)
    assert fill <= _COLLECT_TOP and not full


class TestCollectProgresses(unittest.TestCase):
  def test_collect_progresses(self) -> None:
    low, _ = band_fill({"ph": "collect", "w": 0, "need": 10}, False)
    mid, _ = band_fill({"ph": "collect", "w": 5, "need": 10}, False)
    assert low == 0.0 and 0.0 < mid < _COLLECT_TOP


class TestGoodIsFullAndLatches(unittest.TestCase):
  def test_good_is_full_and_latches(self) -> None:
    fill, full = band_fill({"ph": "good"}, False)
    assert fill == 1.0 and full


class TestFullSurvivesProposeFlicker(unittest.TestCase):
  def test_full_survives_propose_flicker(self) -> None:
    # Once full, a borderline flip to 'propose' must NOT drop the battery.
    fill, full = band_fill({"ph": "propose", "t": 1.1}, True)
    assert fill == 1.0 and full


class TestVerifyDropsFromFullIntoBand(unittest.TestCase):
  def test_verify_drops_from_full_into_band(self) -> None:
    # A genuine new step being checked drops out of full, into [_COLLECT_TOP, _VERIFY_TOP].
    fill, full = band_fill({"ph": "verify", "vw": 0, "vneed": 6}, True)
    assert not full and _COLLECT_TOP <= fill <= _VERIFY_TOP


class TestVerifyProgressesWithinBand(unittest.TestCase):
  def test_verify_progresses_within_band(self) -> None:
    lo, _ = band_fill({"ph": "verify", "vw": 0, "vneed": 6}, False)
    hi, _ = band_fill({"ph": "verify", "vw": 6, "vneed": 6}, False)
    assert lo == _COLLECT_TOP and abs(hi - _VERIFY_TOP) < 1e-9


class TestCollectResetDropsFull(unittest.TestCase):
  def test_collect_reset_drops_full(self) -> None:
    # Evidence lost (back to collect) un-latches full.
    fill, full = band_fill({"ph": "collect", "w": 0, "need": 10}, True)
    assert not full and fill == 0.0


class TestOnroadProgressIsHiddenOnceLocked(unittest.TestCase):
  def test_onroad_progress_is_hidden_once_locked(self) -> None:
    bars = AutoCalBars()

    bars.update_status('{"low": {}, "high": {}}')
    assert bars.in_progress

    bars.update_status("locked")
    assert bars.active
    assert bars.locked
    assert not bars.in_progress


class TestMalformedStatusIsIgnored(unittest.TestCase):
  def test_malformed_status_shows_no_gauges(self) -> None:
    """bp-exp: a status missing a band, or not JSON at all, hides the gauges instead of raising."""
    for raw in ('{"low": {}}', '{"low": {}, "high"', 'garbage'):
      with self.subTest(raw=raw):
        bars = AutoCalBars()
        bars.update_status('{"low": {}, "high": {}}')
        bars.update_status(raw)
        self.assertFalse(bars.active)
        self.assertFalse(bars.in_progress)


class TestScaledRenderDimensionsPreserveDefaultSize(unittest.TestCase):
  def test_scaled_render_dimensions_preserve_default_size(self) -> None:
    default = AutoCalBars()
    doubled = AutoCalBars(scale=2.0)

    assert default.render_width == AutoCalBars.WIDTH
    assert default.render_height == AutoCalBars.HEIGHT
    assert doubled.render_width == AutoCalBars.WIDTH * 2
    assert doubled.render_height == AutoCalBars.HEIGHT * 2


if __name__ == "__main__":
  unittest.main()
