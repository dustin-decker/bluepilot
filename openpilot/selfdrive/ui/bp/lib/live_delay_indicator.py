"""BluePilot: onroad steering-lag calibration indicator (shared by the TICI and MICI HUDs).

Shows the icon while lateralDelay is not yet estimated: white below lagd's MIN_VEGO, green at or above it (the speed
gate is met; lagd's other gates may still reject a sample). Hidden once estimated, and with BPShowLiveDelayIndicator
off.
"""
from typing import Any

import raylib_nb as rl

from openpilot.cereal import log
from openpilot.common.params import Params, UnknownKeyName
from openpilot.selfdrive.locationd.lagd import MIN_VEGO
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import gui_app

PARAM = "BPShowLiveDelayIndicator"
TEXTURE = "../../../bluepilot/assets/images/liveDelay.png"  # for gui_app.texture(), from openpilot/selfdrive/assets
ICON_ASPECT = 270 / 387  # liveDelay.png is 387x270

IDLE = rl.Color(255, 255, 255, 200)     # too slow to collect samples
ACTIVE = rl.Color(60, 220, 120, 235)    # at or above MIN_VEGO, estimating
BACKDROP = rl.Color(0, 0, 0, 65)
PAD = 10
PARAM_REFRESH_FRAMES = 60  # re-read the toggle about once a second


def indicator_color(sm: Any) -> rl.Color | None:
  """The icon's tint this frame, or None to hide it: lateralDelay missing or invalid, or already estimated."""
  if not sm.valid.get('lateralDelay') or sm['lateralDelay'].status == log.LateralDelay.Status.estimated:
    return None
  return ACTIVE if sm['carState'].vEgo >= MIN_VEGO else IDLE


class LiveDelayIndicator:
  def __init__(self, width: int = 64) -> None:
    self.width = width
    self.height = round(width * ICON_ASPECT)
    self._icon = gui_app.texture(TEXTURE, width, self.height)
    self._params = Params()
    self._param_counter = 0
    self._enabled = self._get_enabled()

  def _get_enabled(self) -> bool:
    try:
      return self._params.get_bool(PARAM)
    except UnknownKeyName:  # a dev environment with reduced params
      return True

  def render(self, x: float, y: float) -> None:
    self._param_counter += 1
    if self._param_counter >= PARAM_REFRESH_FRAMES:
      self._param_counter = 0
      self._enabled = self._get_enabled()
    if not self._enabled:
      return
    color = indicator_color(ui_state.sm)
    if color is None:
      return
    backdrop = rl.Rectangle(x - PAD, y - PAD, self.width + PAD * 2, self.height + PAD * 2)
    rl.draw_rectangle_rounded(backdrop, 0.15, 10, BACKDROP)
    rl.draw_texture_ex(self._icon, rl.Vector2(x, y), 0.0, 1.0, color)
