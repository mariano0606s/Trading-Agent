"""Comparación de variantes de investigación sobre el mismo panel y costos."""
import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from collector import archive
from execution_sim import execute
from intraday import contexts
from patterns import Rules, long_signal, plan
from protocol import fingerprint
from regime import classify, permits
from shorts import short_signal
from strategy_demo import sample

VARIANTS = ("P-L","P-S","B-L","B-S","M-L","M-S")


def evaluate(rows, frames, states, variant, filtered, rules, account):
    name,side = variant.split("-")
    sign = 1 if side == "L" else -1
    cash = peak = rules.initial_cash
    drawdown = 0.
    decisions,trades = [],[]
    busy = -1
    for i,(r,f,state) in enumerate(zip(rows,frames,states,strict=True)):
        order = None
        if i <= busy:
            reason = "holding" if i < busy else "exit"
        elif i < 2 or not f or not frames[i-1]:
            reason = "warmup"
        elif state in ("EVENT","STRESS"):
            reason = state.lower()
        else:
            args = (name,rows[i-2:i+1],f,frames[i-1],rules)
            reason = long_signal(*args) if sign == 1 else short_signal(*args,account)
            if reason == "signal" and not permits(state,variant,filtered):
                reason = "regime"
            if reason == "signal":
                order = plan(name,sign,rows[i-1],r,f,rules)
                trade,reason = execute(rows,i,order,account,rules,cash)
                if trade:
                    cash += trade["pnl"]
                    peak = max(peak,cash)
                    drawdown = max(drawdown,1-cash/peak)
                    busy = trade["last_index"]
                    trades.append(trade|{"regime":state,"cash":cash,"signal_index":i})
        decisions.append(dict(end=r["end"],state=state,reason=reason,plan=order))
    return dict(variant=variant,filtered=filtered,decisions=decisions,trades=trades,
        summary=dict(count=len(trades),net=cash-rules.initial_cash,drawdown=drawdown,
                     costs=sum(t["fees"]+t["friction"]+t["borrow"] for t in trades),
                     reasons=dict(Counter(x["reason"] for x in decisions))))


def compare(rows, rules=Rules(), account="CASH"):
    if account not in ("CASH","BORROW_SIM"):
        raise ValueError("Solo simulación")
    frames = contexts(rows)
    states = [classify(r,f,rules) for r,f in zip(rows,frames)]
    results, comparison = {},{}
    for variant in VARIANTS:
        pair = {label:evaluate(rows,frames,states,variant,flag,rules,account)
                for label,flag in (("base",False),("filtered",True))}
        results[variant] = pair
        a,b = (pair[k]["summary"] for k in ("base","filtered"))
        comparison[variant] = dict(base=a,filtered=b,delta_net=b["net"]-a["net"])
    return results,comparison,frames


def encode(obj):
    return json.dumps(obj,sort_keys=True,allow_nan=False,indent=2).encode()


def run(raw, root, account, synthetic):
    digest = sha256(raw).hexdigest()
    archive(root/"original"/(digest+".json"),raw)
    rows = json.loads(raw)
    rules = Rules()
    files = ("intraday","patterns","regime","shorts","execution_sim","strategies",
             "market","protocol","collector","strategy_demo")
    version = fingerprint({f:Path(__file__).with_name(f+".py").read_text(encoding="utf8") for f in files})
    manifest = dict(mode="RESEARCH",live_authorized=False,synthetic=synthetic,
                    original=digest,code=version,account=account,rules=asdict(rules))
    key = fingerprint(manifest)
    folder = root/"reports"/key
    with closing(sqlite3.connect(root/"trials.sqlite")) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS runs(
          id INTEGER PRIMARY KEY, experiment TEXT, manifest TEXT, status TEXT, report TEXT)""")
        run_id = db.execute("INSERT INTO runs(experiment,manifest,status) VALUES(?,?,'STARTED')",
                            (key,encode(manifest).decode())).lastrowid
        db.commit()
        try:
            results,summary,frames = compare(rows,rules,account)
            context = encode([dict(end=r["end"],features=f) for r,f in zip(rows,frames)])
            archive(folder/"context.json",context)
            hashes = {}
            for name,pair in results.items():
                for label,result in pair.items():
                    filename = name+"-"+label+".json"
                    data = encode(result)
                    archive(folder/filename,data)
                    hashes[filename] = sha256(data).hexdigest()
            report = encode(dict(manifest=manifest,comparison=summary,files=hashes,
                                 context_sha256=sha256(context).hexdigest()))
            archive(folder/"report.json",report)
        except Exception:
            db.execute("UPDATE runs SET status='FAILED' WHERE id=?",(run_id,))
            db.commit()
            raise
        db.execute("UPDATE runs SET status='COMPLETE',report=? WHERE id=?",
                   (sha256(report).hexdigest(),run_id))
    return folder/"report.json"


def main():
    cli = argparse.ArgumentParser(description="Comparar seis variantes en modo investigación")
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--input",type=Path)
    cli.add_argument("--root",type=Path,default=Path("data/strategies"))
    cli.add_argument("--account",choices=["CASH","BORROW_SIM"])
    cli.add_argument("--synthetic",action="store_true")
    args = cli.parse_args()
    account = args.account or ("BORROW_SIM" if args.demo else "CASH")
    raw = encode(sample()) if args.demo else args.input.read_bytes()
    report = run(raw,args.root,account,args.demo or args.synthetic)
    print("Variante   Sin filtro   Con filtro   Diferencia neta USD")
    for v,r in json.loads(report.read_bytes())["comparison"].items():
        print(f"{v:8} {r['base']['count']:10} {r['filtered']['count']:12} {r['delta_net']:16.4f}")
    print(report)


if __name__ == "__main__":
    main()
