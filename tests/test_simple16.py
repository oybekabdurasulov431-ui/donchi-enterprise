"""Subprocess keeps application test environment isolated."""
import subprocess,sys
from pathlib import Path

def test_simple16_isolated():
    root=Path(__file__).resolve().parents[1]
    p=subprocess.run([sys.executable,'checks/check_simple16.py'],cwd=root,text=True,capture_output=True,timeout=70)
    assert p.returncode==0,p.stdout+p.stderr
