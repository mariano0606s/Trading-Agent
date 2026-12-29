"""Contrato del laboratorio diario. Fronteras expresadas como índices semiabiertos."""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
import math


def fingerprint(obj):
    raw = json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


@dataclass(frozen=True)
class Protocol:
    asset: str
    benchmark: str
    version: int = 2
    hypothesis: str = "Control técnico: retorno relativo positivo al cierre"
    threshold: float = 0.0
    side_bps: float = 5.0
    commission: float = 0.05
    initial_cash: float = 10000.0
    min_trades: int = 100
    seed: int = 42
    min_sharpe: float = 0.5
    min_profit_factor: float = 1.2
    max_drawdown: float = 0.15

    def __post_init__(self):
        if not self.asset or not self.benchmark or self.asset == self.benchmark:
            raise ValueError("Activo y referencia distintos obligatorios")
        if not all(math.isfinite(v) for v in asdict(self).values() if isinstance(v, float)):
            raise ValueError("Parámetro no finito")
        if not (0 <= self.side_bps < 5000 and self.commission >= 0
                and self.initial_cash > 0 and self.min_trades > 0 and self.seed >= 0):
            raise ValueError("Parámetros de simulación inválidos")


def partitions(n):
    if n < 100:
        raise ValueError("Se requieren al menos 100 sesiones sincronizadas")
    a, b = 3*n//5, 4*n//5
    mid = (a+b)//2
    return {"development": (0,a), "validation": (a,b), "final": (b,n),
            "folds": ((0,a,mid), (0,mid,b))}


def protect_sessions(db,asset,dates,key,final=None):
    """Consultar y, solo en validacion, reservar dentro de BEGIN IMMEDIATE."""
    db.execute("""CREATE TABLE IF NOT EXISTS holdout(
        asset TEXT, session TEXT, owner TEXT, PRIMARY KEY(asset,session))""")
    db.execute("CREATE TABLE IF NOT EXISTS reserved(dataset TEXT PRIMARY KEY, protocol_id TEXT)")
    # Incorporar las reservas anteriores a la version 2 desde manifiestos congelados.
    import json
    for owner,raw in db.execute("""SELECT DISTINCT r.protocol_id,t.manifest FROM reserved r
            LEFT JOIN trials t ON t.protocol_id=r.protocol_id AND t.state='FROZEN'
            WHERE NOT EXISTS (SELECT 1 FROM holdout h WHERE h.owner=r.protocol_id)"""):
        m=json.loads(raw) if raw else {}
        if not m.get("sessions"):
            raise ValueError("Tramo final ya abierto sin fechas verificables")
        a,b=m["windows"]["final"]
        db.executemany("INSERT INTO holdout VALUES(?,?,?)",
                       [(m["protocol"]["asset"],d,owner) for d in m["sessions"][a:b]])
    # Ningún propietario puede entrenar sobre un tramo final, ni siquiera el original.
    locked={d for d,owner in db.execute("SELECT session,owner FROM holdout WHERE asset=?",(asset,))
            if final is None or owner!=key}
    if locked.intersection(dates):
        raise ValueError("Tramo final ya abierto bajo otro protocolo")
    if final is not None:
        a,b=final
        db.executemany("INSERT OR IGNORE INTO holdout VALUES(?,?,?)",
                       [(asset,d,key) for d in dates[a:b]])


def panel_digest(pairs):
    from datetime import date
    def encode(row):
        return {k:v.isoformat() if isinstance(v,date) else v for k,v in row.items()}
    return fingerprint([[encode(x),encode(y)] for x,y in pairs])


def contract(pairs,p):
    windows=partitions(len(pairs))
    start=windows["final"][0]
    return dict(protocol=asdict(p),windows=windows,sessions=[str(x["session"]) for x,_ in pairs],
                development=panel_digest(pairs[:start]),dataset=panel_digest(pairs[start:]))
