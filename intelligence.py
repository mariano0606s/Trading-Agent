"""Fase 6. Investigación de documentos y señales, sin acceso al bróker."""
from argparse import ArgumentParser
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import sqlite3

from collector import archive
from intel_demo import documents
from intel_experiment import ARMS,experiment
from intel_feed import strict_json,WINDOW
from market_intelligence import MODEL,LATENCY
from patterns import Rules
from strategies import encode
from strategy_demo import sample

BASE = Path(__file__).resolve().parent


def demo():
    rows=sample()
    return encode(dict(synthetic=True,rows=rows,documents=documents(rows)))


def version():
    files = ["intelligence","intel_demo","intel_feed","intel_facts","intel_experiment",
             "market_intelligence","strategies","strategy_demo","patterns","execution_sim",
             "regime","intraday","market","collector","shorts","protocol"]
    return {name:sha256((BASE/(name+".py")).read_text(encoding="utf8").encode()).hexdigest()
            for name in files}


def save(root,digest,account,data):
    if account not in ("CASH","BORROW_SIM"):
        raise ValueError("Perfil no autorizado")
    required={"synthetic","rows","documents"}
    if (type(data) is not dict or set(data) not in (required,required|{"responses"})
            or type(data["synthetic"]) is not bool or type(data["rows"]) is not list
            or type(data["documents"]) is not list or type(data.get("responses",{})) is not dict):
        raise ValueError("Paquete de investigación inválido")
    external="responses" in data
    manifest=dict(source=digest,synthetic=data["synthetic"],mode="RESEARCH",
                  account=account,live_authorized=False,code=version(),rules=asdict(Rules()),
                  window_seconds=int(WINDOW.total_seconds()),model="recorded" if external else MODEL,
                  simulated_latency_seconds=None if external else int(LATENCY.total_seconds()),
                  bars=len(data["rows"]),documents=len(data["documents"]))
    summary,history,trace=experiment(data["rows"],data["documents"],account,data.get("responses"))
    key=sha256(encode(manifest)).hexdigest()
    folder=root/"reports"/key
    files={}
    def store(name,content):
        raw=encode(content)
        archive(folder/name,raw)
        files[name]=sha256(raw).hexdigest()
    store("context.json",trace)
    for arm,variants in history.items():
        for variant,log in variants.items():
            store(arm+"-"+variant+".json",log)
    blocked={arm:sum(t["blocked"][arm] for t in trace) for arm in ARMS}
    report=dict(manifest=manifest,comparison=summary,files=files,blocked_bars=blocked,
                verdict="RESEARCH_ONLY")
    archive(folder/"report.json",encode(report))
    return folder/"report.json"


def run(raw,root,account):
    digest=sha256(raw).hexdigest()
    archive(root/"original"/(digest+".json"),raw)
    with closing(sqlite3.connect(root/"trials.sqlite")) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS trials(id INTEGER PRIMARY KEY,
                   source TEXT, account TEXT, status TEXT, report_sha256 TEXT)""")
        trial=db.execute("INSERT INTO trials(source,account,status) VALUES(?,?,'STARTED')",
                         (digest,account)).lastrowid
        db.commit()
        try:
            path=save(root,digest,account,strict_json(raw))
            checksum=sha256(path.read_bytes()).hexdigest()
        except Exception:
            db.execute("UPDATE trials SET status='FAILED' WHERE id=?",(trial,))
            db.commit()
            raise
        db.execute("UPDATE trials SET status='COMPLETE', report_sha256=? WHERE id=?",
                   (checksum,trial))
    return path


if __name__=="__main__":
    parser=ArgumentParser(description="Investigación local del agente 04")
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--input",type=Path)
    parser.add_argument("--root",type=Path,default=Path("data/intelligence"))
    parser.add_argument("--account",choices=["CASH","BORROW_SIM"],default="CASH")
    args=parser.parse_args()
    path=run(demo() if args.demo else args.input.read_bytes(),args.root,args.account)
    report=strict_json(path.read_bytes())
    print("Variante | Operaciones: agenda / noticias / modelo | Cambio neto USD: noticias / modelo")
    for v,row in report["comparison"].items():
        print(v,[row["arms"][a]["count"] for a in ARMS],
              [round(row["increment"][a]["net"],4) for a in ARMS[1:]])
    print(report["blocked_bars"])
    print(path)
