"""Isolate 1.5 checks in disposable DB and independent interpreter."""
import subprocess,sys
from pathlib import Path

def test_enterprise15_isolated():
    root=Path(__file__).resolve().parents[1]
    p=subprocess.run([sys.executable,'-m','pytest','checks/check_enterprise15.py','-q'],cwd=root,text=True,capture_output=True,timeout=75)
    assert p.returncode==0,p.stdout+p.stderr
