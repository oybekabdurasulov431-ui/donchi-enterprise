"""Run in a subprocess to keep the test database outside production."""
import subprocess,sys
from pathlib import Path

def test_enterprise14_isolated():
    project=Path(__file__).resolve().parents[1]
    p=subprocess.run([sys.executable,'-m','pytest','checks/check_enterprise14.py','-q'],cwd=project,text=True,capture_output=True,timeout=55)
    assert p.returncode==0,p.stdout+p.stderr
