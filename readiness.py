"""Contraste contable offline de los informes sintéticos. No concede permisos."""
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from intelligence import demo,run
from intel_feed import strict_json
from intel_experiment import ARMS
from strategies import VARIANTS


def match(actual,expected):
    if not isclose(actual,expected,rel_tol=1e-11,abs_tol=1e-8):
        raise ValueError("Diferencia contable")


def inspect_variant(log,rows,rules,variant,profile):
    sign=1 if variant.endswith("-L") else -1
    cash=rules["initial_cash"]
    k=rules["friction_bps"]/10000
    last=-1
    if log["variant"]!=variant or (sign<0 and profile=="CASH" and log["trades"]):
        raise ValueError("Variante o permiso inválido")
    for t in log["trades"]:
        i,j=t["signal_index"],t["last_index"]
        if not last<i<j<len(rows) or t["signal"]!=rows[i]["end"] or t["exit_bar"]!=rows[j]["end"]:
            raise ValueError("Secuencia temporal inválida")
        last=j
        raw=rows[i+1]["open"]
        entry=raw*(1+sign*k)
        bar=rows[j]
        reason=t["reason"]
        if reason in ("target","stop"):
            price=t["plan"][reason]
        elif reason in ("gap_stop","event","forced_cover"):
            price=bar["open"]
        elif reason in ("close","timeout"):
            price=bar["close"]
        else:
            raise ValueError("Salida desconocida")
        loan=0
        if sign<0:
            end=j if reason=="forced_cover" else j+1
            loan=entry*max(r["open_borrow"]["annual_rate"] for r in rows[i+1:end])/360
        exit_fill=price*(1-sign*k)
        pnl=sign*(exit_fill-entry)-2*rules["fee"]-loan
        cash+=pnl
        for field,value in dict(entry=entry,exit=exit_fill,borrow=loan,fees=2*rules["fee"],
                                gross=sign*(price-raw),cash=cash,pnl=pnl).items():
            match(t[field],value)
    match(log["summary"]["net"],cash-rules["initial_cash"])
    if log["summary"]["count"]!=len(log["trades"]):
        raise ValueError("Recuento inconsistente")
    return len(log["trades"])


def evaluate(root):
    raw=demo()
    rows=strict_json(raw)["rows"]
    result=dict(source=sha256(raw).hexdigest(),synthetic=True,live_authorized=False,
                external_paper_authorized=False,profiles={},
                missing=["licensed_history","borrow_source","labeled_events","observed_cost_latency",
                         "recovery_targets","operator_approval"])
    for profile in ("CASH","BORROW_SIM"):
        path=run(raw,root/profile,profile)
        report=strict_json(path.read_bytes())
        manifest=report["manifest"]
        if manifest["source"]!=result["source"] or manifest["account"]!=profile:
            raise ValueError("Origen inconsistente")
        variants=result["profiles"][profile]={}
        for v in VARIANTS:
            counts={}
            for arm in ARMS:
                name=f"{arm}-{v}.json"
                payload=(path.parent/name).read_bytes()
                if sha256(payload).hexdigest()!=report["files"][name]:
                    raise ValueError("Registro alterado")
                log=strict_json(payload)
                counts[arm]=inspect_variant(log,rows,manifest["rules"],v,profile)
                if log["summary"]!=report["comparison"][v]["arms"][arm]:
                    raise ValueError("Informe inconsistente")
            variants[v]=dict(counts=counts,verdict="NOT_PERMITTED" if
                profile=="CASH" and v.endswith("-S") else "INSUFFICIENT_EVIDENCE")
    return result


if __name__=="__main__":
    folder=Path("data/readiness")
    report=evaluate(folder)
    path=folder/"review.json"
    path.write_text(json.dumps(report,indent=2),encoding="utf8")
    print(path)
