"""Generar evidencia de ejecución para las matrices R y T de la auditoría."""
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from xml.etree import ElementTree

ROOT=Path(__file__).resolve().parent
EXTRA={
    "R20":["test_a02_separate","test_a02_reopened","test_concurrent_seals",
           "test_staged_veto","test_idempotent"],
    "R04":["test_a04_separate_fees","test_fee_changes_cash_floor"],
    "R11":["test_a05_gate","test_overlapping_writers"],
    "R10":["test_a11_reference_identity","test_a11_renamed","test_a11_catalog"],
    "R02":["test_r03_order_after_backup","test_external_order"],
    "R07":["test_t06"],"R08":["test_t06"],"R13":["test_calendar","test_a07_failed_seal","test_a07_unknown"],
    "T01":["test_r04"],"T03":["test_two_writers"],"T05":["test_fee_changes_cash_floor"],
    "T07":["test_sequence","test_recheck_and_recall"],"T08":["test_adjustment","test_absences_and_universe"],
    "T09":["test_r12","test_r16"],"T16":["test_r21"],"T19":["test_watch"],
    "T27":["test_r17","test_refresh_at_submit"],"T30":["test_partial_disconnect_halt_restore"]
}


def evidence(cases):
    matrix={}
    for prefix,count in (("R",21),("T",30)):
        for n in range(1,count+1):
            code=f"{prefix}{n:02}"
            if code=="T29":
                matrix[code]=dict(status="excluded",reason="Sin autorización ni adaptador real")
                continue
            required=EXTRA.get(code,[])
            names={k.split("::")[-1].split("[")[0] for k in cases}
            found=[k for k in cases if k.split("::")[-1].split("[")[0] in required or
                   re.search(r"(?:^|_)"+code.lower()+r"(?:_|$)",k.split("::")[-1].split("[")[0])]
            ok=found and set(required)<=names and all(cases[k] for k in found)
            matrix[code]=dict(status="passed" if ok else "incomplete",tests=found)
    return matrix


def main():
    out=ROOT/"data"/"quality"
    out.mkdir(parents=True,exist_ok=True)
    xml=out/"suite.xml"
    xml.unlink(missing_ok=True)
    run=subprocess.run([sys.executable,"-m","pytest","-q","--tb=short","--junitxml",str(xml)],cwd=ROOT)
    cases={c.get("classname")+"::"+c.get("name"):not any(
        x.tag in ("failure","error","skipped") for x in c) for c in ElementTree.parse(xml).iter("testcase")}
    matrix=evidence(cases)
    missing=[k for k,v in matrix.items() if v["status"]=="incomplete"]
    files=sorted([*ROOT.glob("*.py"),ROOT/"config.toml",ROOT/"requirements.txt"])
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    report=dict(python=platform.python_version(),files=hashes,tests=len(cases),matrix=matrix,
                success=not run.returncode and not missing and all(cases.values()),live_authorized=False)
    (out/"matrix.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
    print("Matriz",out/"matrix.json","Incompletos",missing)
    return 0 if report["success"] else 1


if __name__=="__main__":
    sys.exit(main())
