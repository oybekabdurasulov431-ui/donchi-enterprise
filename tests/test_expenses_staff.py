"""Run the independent staff/finance security scenario in a separate process.

The earlier integration suite imports its own fresh SQLite DB at module import time.
Each suite must retain its own process for deterministic tenant isolation.
"""
from pathlib import Path
import subprocess
import sys


def test_expenses_and_staff_scenario():
    root=Path(__file__).resolve().parents[1]
    proc=subprocess.run([sys.executable,'-m','pytest','-q','checks/check_expenses_staff.py'],
                        cwd=root,capture_output=True,text=True,timeout=90)
    assert proc.returncode==0,proc.stdout+'\n'+proc.stderr
