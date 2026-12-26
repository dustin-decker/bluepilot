"""BluePilot (bp-exp): the camera reset keeps the steering learning, and the steering resets are confirmed and offroad
only (bp/lib/calibration_reset.py and its hooks in Device's reset, comma 3X and mici)."""
import unittest
from types import SimpleNamespace
from typing import Any
from unittest import mock

from openpilot.cereal import messaging
from openpilot.selfdrive.ui.bp.lib import calibration_reset as reset
from openpilot.system.ui.widgets import DialogResult


class _Params:
  def __init__(self) -> None:
    self.values: dict[str, Any] = dict.fromkeys(['CalibrationParams', 'LiveDelay', 'LiveTorqueParameters', 'LiveParametersV2',
                                                 'FordAngleAutoCalState', 'FordLowSpeedFactor_ang'], b'learned')
    self.values['IsOffroad'] = True

  def get(self, key: str) -> Any:
    return self.values.get(key)

  def get_bool(self, key: str) -> bool:
    return bool(self.values.get(key))

  def remove(self, key: str) -> None:
    self.values.pop(key, None)

  def put_bool(self, key: str, value: bool, **kwargs: Any) -> None:
    self.values[key] = value


def _dialog(message: str, *args: Any, **kwargs: Any) -> Any:
  return SimpleNamespace(message=message, callback=kwargs.get('callback') or args[-1],
                         _slider=SimpleNamespace(_label=SimpleNamespace(set_font_size=lambda _: None)))


class TestCameraReset(unittest.TestCase):
  def test_camera_only_preserves_steering_learning(self) -> None:
    for restart in (False, True):
      with self.subTest(restart=restart):
        params: Any = _Params()
        expected = {k: v for k, v in params.values.items() if k != 'CalibrationParams'}
        if restart:
          expected['OnroadCycleRequested'] = True
        reset.reset_camera_calibration(params, restart=restart)
        self.assertEqual(params.values, expected)

  def test_device_reset_clears_the_camera_only(self) -> None:
    from openpilot.selfdrive.ui.layouts.settings import device
    params = _Params()
    state = SimpleNamespace(params=params, engaged=False)
    shown: list[Any] = []
    with mock.patch.object(device, 'ui_state', state), \
         mock.patch.object(device, 'gui_app', SimpleNamespace(push_widget=shown.append)), \
         mock.patch.object(device, 'ConfirmDialog', lambda message, action, callback: SimpleNamespace(callback=callback)):
      layout: Any = SimpleNamespace(_params=params, _update_calib_description=lambda: None)
      device.DeviceLayout._reset_calibration_prompt(layout)
      before = params.values.copy()
      callback = shown[-1].callback
      callback(DialogResult.CANCEL)
      self.assertEqual(params.values, before)
      state.engaged = True
      callback(DialogResult.CONFIRM)
      self.assertEqual(params.values, before)
      state.engaged = False
      callback(DialogResult.CONFIRM)
    expected = {k: v for k, v in before.items() if k != 'CalibrationParams'}
    expected['OnroadCycleRequested'] = True
    self.assertEqual(params.values, expected)


class TestSteeringReset(unittest.TestCase):
  def _prompt(self, key: str, big_ui: bool) -> tuple[_Params, Any, list[Any]]:
    from openpilot.selfdrive.ui.mici.widgets import dialog as mici
    params = _Params()
    state = SimpleNamespace(params=params, started=False, engaged=False)
    shown: list[Any] = []
    patches = (
      mock.patch.object(reset, 'ui_state', state),
      mock.patch.object(reset, 'gui_app', SimpleNamespace(big_ui=lambda: big_ui, push_widget=shown.append, texture=lambda *a: None)),
      mock.patch.object(reset, 'ConfirmDialogBP', _dialog),
      mock.patch.object(reset, 'alert_dialog_bp', lambda msg: SimpleNamespace(message=msg)),
      mock.patch.object(mici, 'BigConfirmationDialog', _dialog),
      mock.patch.object(mici, 'BigDialog', lambda _, msg: SimpleNamespace(message=msg)),
    )
    for p in patches:
      p.start()
      self.addCleanup(p.stop)
    return params, state, shown

  def test_requires_confirmation_and_rechecks_offroad(self) -> None:
    for big_ui in (False, True):
      for key in ('LiveDelay', 'LiveTorqueParameters'):
        with self.subTest(big_ui=big_ui, key=key):
          params, state, shown = self._prompt(key, big_ui)
          before = params.values.copy()
          reset.prompt_steering_reset(key)
          self.assertEqual(params.values, before)
          assert 'relearning' in shown[-1].message.lower()
          confirm = shown[-1].callback
          if big_ui:
            confirm(DialogResult.CANCEL)
            self.assertEqual(params.values, before)
          state.started = True  # the car came on while the dialog was open
          confirm()
          self.assertEqual(params.values, before)
          state.started = False
          params.values['IsOffroad'] = False
          confirm()
          assert key in params.values
          params.values['IsOffroad'] = True
          confirm()
          self.assertEqual(params.values, {k: v for k, v in before.items() if k != key})

  def test_refused_with_the_vehicle_on(self) -> None:
    for gate in ('engaged', 'started', 'IsOffroad', 'IsOffroad unset'):
      with self.subTest(gate=gate):
        params, state, shown = self._prompt('LiveDelay', True)
        if gate == 'IsOffroad':
          params.values[gate] = False
        elif gate == 'IsOffroad unset':
          del params.values['IsOffroad']
        else:
          setattr(state, gate, True)
        before = params.values.copy()
        reset.prompt_steering_reset('LiveDelay')
        assert 'vehicle off' in shown[-1].message
        self.assertEqual(params.values, before)

  def test_progress_in_its_own_reset_description(self) -> None:
    for key, field in (('LiveDelay', 'lateralDelay'), ('LiveTorqueParameters', 'lateralTorqueParameters')):
      with self.subTest(key=key):
        params: Any = _Params()
        msg = messaging.new_message(field)
        getattr(msg, field).calPerc = 73
        params.values[key] = msg.to_bytes()
        assert '73%' in reset.steering_learning_description(params, key)
        params.values[key] = b'invalid'
        assert 'Relearning takes time' in reset.steering_learning_description(params, key)


if __name__ == "__main__":
  unittest.main()
