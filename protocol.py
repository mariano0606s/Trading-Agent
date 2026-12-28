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
    version: int = 1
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
