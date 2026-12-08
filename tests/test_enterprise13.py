"""Run 1.3 integration suite in its own process and temporary database."""
import subprocess
import sys
from pathlib import Path

def test_enterprise13_process_isolation():
    project=Path(__file__).resolve().parents[1]
    result=subprocess.run([sys.executable,'-m','pytest','checks/check_enterprise13.py','-q'],cwd=project,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=45)
    assert result.returncode==0,result.stdout
