"""BluePilot (bp-exp): separate, confirmed resets for the camera and the steering learning.

Device's reset clears the camera calibration only, so changing a driving model doesn't throw away steering-delay and
torque learning that took many drives. The steering resets live in BluePilot's lateral settings, each confirmed, and
only offroad.
"""
from openpilot.cereal import log, messaging
from openpilot.common.params import Params
from openpilot.common.swaglog import cloudlog
from openpilot.selfdrive.ui.bp.widgets.confirm_dialog_bp import ConfirmDialogBP, alert_dialog_bp
from openpilot.selfdrive.ui.ui_state import ui_state
from openpilot.system.ui.lib.application import gui_app
from openpilot.system.ui.lib.multilang import tr
from openpilot.system.ui.widgets import DialogResult, Widget

# the steering learning a reset clears: Params key -> the logged field its bytes hold
STEERING_KEYS = {
  'LiveDelay': 'lateralDelay',
  'LiveTorqueParameters': 'lateralTorqueParameters',
}


def reset_camera_calibration(params: Params, restart: bool = False) -> None:
  """Clear the camera calibration only; the learned steering delay, torque and vehicle parameters stay."""
  params.remove('CalibrationParams')
  if restart:
    params.put_bool('OnroadCycleRequested', True, block=True)


def steering_learning_description(params: Params, key: str) -> str:
  desc = tr('Relearning takes time over future drives. Vehicle must be off to reset.')
  data = params.get(key)
  if data:
    try:
      event = messaging.log_from_bytes(data, log.Event)
      progress = getattr(event, STEERING_KEYS[key]).calPerc
      desc += '<br><br>' + tr('Learning is {}% complete.').format(round(progress))
    except Exception:
      cloudlog.exception('invalid ' + key)
  return desc


def _offroad() -> bool:
  return not ui_state.started and not ui_state.engaged and ui_state.params.get_bool('IsOffroad')


def prompt_steering_reset(key: str) -> None:
  """Ask, then clear one steering learning key (STEERING_KEYS); refused with the vehicle on."""
  title, short_title = {
    'LiveDelay': (tr('Reset Steering Delay Calibration'), tr('reset steering delay?')),
    'LiveTorqueParameters': (tr('Reset Learned Torque Parameters'), tr('reset learned torque?')),
  }[key]
  from openpilot.selfdrive.ui.mici.widgets.dialog import BigConfirmationDialog, BigDialog

  if not _offroad():
    message = tr('Turn the vehicle off before resetting steering calibration.')
    gui_app.push_widget(alert_dialog_bp(message) if gui_app.big_ui() else BigDialog('', message))
    return

  def reset(result: DialogResult = DialogResult.CONFIRM) -> None:
    # recheck on confirm: the dialog may have stayed open through ignition on
    if result == DialogResult.CONFIRM and _offroad():
      ui_state.params.remove(key)

  dialog: Widget
  if gui_app.big_ui():
    message = title + '?\n\n' + tr('Relearning takes time over future drives.')
    dialog = ConfirmDialogBP(message, tr('Reset and Relearn'), tr('Cancel'), callback=reset)
  else:
    message = short_title + '\n' + tr('relearning takes\ndriving time')
    dialog = BigConfirmationDialog(message, gui_app.texture('icons_mici/settings/device/lkas.png', 64, 34), reset)
    dialog._slider._label.set_font_size(32)
  gui_app.push_widget(dialog)
