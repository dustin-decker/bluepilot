#!/usr/bin/env python3
"""Ensure the static gate catches real integration mistakes, without native builds.

BluePilot (bp-exp): on 7.1, Params is plain Python (openpilot/common/params.py) and get() is untyped, so the 6.x probe
that a typed key's value was read as bytes (it relied on a checked-in stub of the native binding) no longer applies."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
  imports = 'from openpilot.common.params import Params\nfrom openpilot.common.swaglog import cloudlog\n'
  cases = {
    'valid asynchronous write and structured logging': (
      'Params().put("CurrentRoute", "route", block=False)\ncloudlog.event("observation", id="test")', None),
    'removed Params API': ('Params().put_nonblocking("CurrentRoute", "route")', '[attr-defined]'),
    'plain info with structured keywords': ('cloudlog.info("observation", id="test")', '[call-arg]'),
    'plain warning with structured keywords': ('cloudlog.warning("evidence", failures=[])', '[call-arg]'),
  }
  for name, (source, expected) in cases.items():
    with tempfile.TemporaryDirectory() as directory:
      probe = Path(directory) / 'probe.py'
      probe.write_text(imports + source)
      result = subprocess.run([sys.executable, '-m', 'mypy', '--config-file', str(ROOT / 'mypy.ini'), str(probe)],
                              capture_output=True, text=True, cwd=ROOT)
    if expected is None:
      assert result.returncode == 0, result.stdout + result.stderr
    else:
      assert result.returncode == 1 and expected in result.stdout, result.stdout + result.stderr
    print(f'PASS: {name}')


if __name__ == '__main__':
  main()
