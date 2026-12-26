"""BluePilot (bp-exp): the closed-loop diagnostic simulation runs the 7.1 angle strategy and stays bounded."""
import unittest
from types import SimpleNamespace

import numpy as np

from openpilot.bluepilot.tools.autocal_simulate import ResponseModel, simulate


class TestAutoCalSimulate(unittest.TestCase):
  def test_closed_loop_is_finite_and_bounded(self) -> None:
    cp = SimpleNamespace(carFingerprint='FORD_EXPLORER_MK6')
    model: ResponseModel = {'coefficients': [0.9, -0.15, 0.6], 'delay_samples': 3}
    for speed in (15.0, 26.82):
      for high in (1.0, 1.1):
        with self.subTest(speed=speed, high=high):
          data = simulate(cp, None, model, speed, high)
          self.assertEqual(data.shape, (800, 5))
          self.assertTrue(np.isfinite(data).all())
          self.assertLessEqual(np.max(np.abs(data[:, 3])), 0.5)  # path angle stays in the wire's range
          self.assertLess(np.max(np.abs(data[:, 4])), 45.0)  # a modest curve, not a wheel runaway


if __name__ == '__main__':
  unittest.main()
