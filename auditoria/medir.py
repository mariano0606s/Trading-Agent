"""Medición local exploratoria con salidas temporales y perfiles sintéticos."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def measure():
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("pipeline","lab","strategies","capital","paper","intelligence"):
            for account in ([""] if name in ("pipeline","lab") else ["CASH","BORROW_SIM"]):
                key = name+" "+account
                runs = []
                for i in range(2):
                    out = Path(tmp)/name/account/str(i)
                    cmd = [sys.executable,name+".py","--demo","--root",str(out)]
                    if account:
                        cmd.extend(["--account",account])
                    start = time.perf_counter()
                    subprocess.run(cmd,check=True,stdout=subprocess.PIPE)
                    elapsed = time.perf_counter()-start
                    report, = out.rglob("report.json")
                    runs.append(dict(seconds=round(elapsed,3),
                                     sha256=sha256(report.read_bytes()).hexdigest()))
                results[key.strip()] = dict(runs=runs,identical=runs[0]["sha256"]==runs[1]["sha256"])
    return results


if __name__=="__main__":
    print(json.dumps(measure(),indent=2))
