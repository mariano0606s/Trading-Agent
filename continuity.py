"""Puntos de control PAPER en otra base SQLite del mismo equipo."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
from uuid import uuid4


def journal_path(broker):
    return Path(str(broker.path)+".continuity.sqlite")


def attach(db,path,restore=False):
    """Iniciar una única transacción de libro y diario, sin WAL."""
    if path is not None:
        exists=db.execute("SELECT 1 FROM sqlite_master WHERE name='checkpoint'").fetchone()
        if (exists or restore) and not path.is_file():
            raise ValueError("Falta el diario de continuidad")
        db.execute("ATTACH DATABASE ? AS durable",(str(path),))
        for name in ("main","durable"):
            if db.execute(f"PRAGMA {name}.journal_mode").fetchone()[0]!="delete":
                raise ValueError("PAPER requiere journal_mode DELETE")
            db.execute(f"PRAGMA {name}.synchronous=FULL")
    db.execute("BEGIN IMMEDIATE")
    if path is None:
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='checkpoint'").fetchone():
            raise ValueError("Libro PAPER sin diario")
        return
    if not exists:
        if restore or db.execute("SELECT 1 FROM durable.sqlite_master WHERE name='head'").fetchone():
            raise ValueError("Libro sin vínculo de continuidad")
        if "paper" in json.loads(db.execute("SELECT state FROM account").fetchone()[0]):
            raise ValueError("Libro antiguo sin evidencia de continuidad")
        db.execute("CREATE TABLE main.checkpoint(identity TEXT, seq INTEGER)")
        db.execute("CREATE TABLE durable.head(identity TEXT, seq INTEGER)")
        db.execute("""CREATE TABLE durable.records(seq INTEGER PRIMARY KEY,
                   state TEXT NOT NULL, events TEXT NOT NULL, used TEXT NOT NULL)""")
        identity=uuid4().hex
        for table in ("main.checkpoint","durable.head"):
            db.execute(f"INSERT INTO {table} VALUES(?,0)",(identity,))
    identity,seq=db.execute("SELECT * FROM main.checkpoint").fetchone()
    uid,head=db.execute("SELECT * FROM durable.head").fetchone()
    last=db.execute("SELECT coalesce(max(seq),0) FROM durable.records").fetchone()[0]
    if identity!=uid or head!=last or seq>head or (seq!=head and not restore):
        raise ValueError("Libro obsoleto o discontinuidad del diario")
    if restore:
        if db.execute("SELECT count(*) FROM durable.records").fetchone()[0]!=head:
            raise ValueError("Secuencia incompleta")
        for n,state,events,used in db.execute(
                "SELECT * FROM durable.records WHERE seq>? ORDER BY seq",(seq,)):
            if n!=seq+1:
                raise ValueError("Secuencia incompleta")
            db.executemany("INSERT INTO events VALUES(?,?,?,?,?)",json.loads(events))
            db.executemany("INSERT INTO used(rowid,intent) VALUES(?,?)",json.loads(used))
            db.execute("UPDATE account SET state=?",(state,))
            seq=n
        db.execute("UPDATE main.checkpoint SET seq=?",(seq,))
    return (head,db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0],
            db.execute("SELECT coalesce(max(rowid),0) FROM used").fetchone()[0])


def commit_record(db,cursor,state):
    if cursor is None:
        return
    seq,ev,ids=cursor
    new_events=db.execute("SELECT * FROM events WHERE seq>? ORDER BY seq",(ev,)).fetchall()
    new_ids=db.execute("SELECT rowid,intent FROM used WHERE rowid>? ORDER BY rowid",(ids,)).fetchall()
    db.execute("INSERT INTO durable.records VALUES(?,?,?,?)",
               (seq+1,state,json.dumps(new_events),json.dumps(new_ids)))
    db.execute("UPDATE main.checkpoint SET seq=?",(seq+1,))
    db.execute("UPDATE durable.head SET seq=?",(seq+1,))


def replay(target,broker):
    with closing(sqlite3.connect(target)) as db, db:
        cursor=attach(db,journal_path(broker),restore=True)
        book=json.loads(db.execute("SELECT state FROM account").fetchone()[0])
        book["paper"].update(review=True,recovery=True)
        state=json.dumps(book)
        db.execute("UPDATE account SET state=?",(state,))
        commit_record(db,cursor,state)
