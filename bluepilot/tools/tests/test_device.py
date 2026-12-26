"""BluePilot (bp-exp): the device helper builds only offroad, and stops the build at ignition without touching the tree."""
import unittest
from types import SimpleNamespace
from typing import Any, cast
from unittest import mock

from openpilot.bluepilot.tools import device


class TestDevice(unittest.TestCase):
  def test_build_fails_closed(self) -> None:
    for param, started, fresh in ((b'0', True, True), (b'', False, True), (b'1', False, False), (b'1', True, True),
                                  (b'true', False, True)):
      with self.subTest(param=param, started=started, fresh=fresh), self.assertRaises(RuntimeError):
        device.require_offroad(param, started, fresh)

  def test_confirmed_offroad(self) -> None:
    device.require_offroad(b'1', False, True)

  def test_build_stops_on_ignition_and_preserves_tree(self) -> None:
    calls: list[Any] = []

    class State:
      valid = {'deviceState': True}
      recv_time = {'deviceState': 10}
      updates = 0

      def update(self, _timeout: int) -> None:
        self.updates += 1

      def __getitem__(self, _service: str) -> SimpleNamespace:
        return SimpleNamespace(started=self.updates > 1)

    class Child:
      pid = 123

      def poll(self) -> None:
        return None

      def wait(self, timeout: float | None) -> None:
        calls.append(('wait', timeout))

    def spawn(argv: list[str], **kwargs: Any) -> Child:
      calls.append(argv)
      assert kwargs['start_new_session']
      return Child()

    with mock.patch.object(device.Path, 'read_bytes', lambda _: b'1'), \
         mock.patch.object(device.time, 'monotonic', lambda: 10), \
         mock.patch.object(device.subprocess, 'Popen', spawn), \
         mock.patch.object(device.os, 'killpg', lambda pid, sig: calls.append(('kill', pid, sig))), \
         self.assertRaises(RuntimeError):
      device.guarded_build(cast(Any, State()))
    self.assertEqual(calls, [['scons', '-j4'], ('kill', 123, device.signal.SIGTERM), ('wait', 5)])


if __name__ == "__main__":
  unittest.main()
