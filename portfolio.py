"""09. Clasificación y propuestas sin autoridad de ejecución."""
from collections import defaultdict
from dataclasses import dataclass, asdict
from intraday import REFERENCES
from ledger import balances
from strategies import VARIANTS


@dataclass(frozen=True)
class Signal:
    intent: str
    symbol: str
    sector: str
    strategy: str
    price: int
    stop: int
    liquidity: int
    at: int
    expires: int
    slip: int = 10
    variable: int = 2
    fixed: int = 100
    lot: int = 1
    borrow: int = 0
    borrow_until: int = 0
    loan_cost: int | None = None
    scores: tuple = (50,50,50,50,50)

    @property
    def side(self):
        return 1 if self.strategy.endswith("-L") else -1

    def __post_init__(self):
        if self.strategy not in VARIANTS or not self.intent or not self.sector:
            raise ValueError("Intención incompleta")
        if (not self.symbol or not self.sector.strip() or self.symbol != self.symbol.strip().upper()
                or self.symbol in REFERENCES):
            raise ValueError("Símbolo inválido")
        for k,v in asdict(self).items():
            if k=="loan_cost" and v is None and self.side==1:
                continue
            if k not in ("intent","symbol","sector","strategy","scores") and (type(v) is not int or v < 0):
                raise ValueError(k)
        if (self.lot == 0 or min(self.price,self.stop) <= 0 or self.expires <= self.at
                or self.side*(self.price-self.stop) <= 0):
            raise ValueError("Precio, stop, plazo o lote inválido")
        if len(self.scores)!=5 or any(type(x) is not int or not 0<=x<=100 for x in self.scores):
            raise ValueError("Puntuación inválida")


def rank(s, baseline=False):
    # Entradas normalizadas en dirección de la operación, también en cortos.
    if baseline:
        return s.scores[0]
    return sum(w*x for w,x in zip((35,25,20,10,10),s.scores))/100


def resolve(signals, blocked=(), baseline=False):
    groups = defaultdict(list)
    for s in signals:
        groups[s.symbol].append(s)
    selected, rejected = [],{}
    key = lambda s: (-rank(s,baseline),s.symbol,s.intent)
    for symbol, group in groups.items():
        if symbol in blocked:
            reason = "occupied"
        elif len({s.side for s in group}) > 1:
            reason = "conflict"
        else:
            winner = min(group,key=key)
            selected.append(winner)
            group = [s for s in group if s is not winner]
            reason = "lower_rank"
        rejected.update({s.intent:reason for s in group})
    return sorted(selected,key=key),rejected


def quote(s, qty):
    fees = s.fixed+qty*(s.variable+(s.loan_cost if s.side < 0 else 0))
    risk = fees+qty*(abs(s.price-s.stop)+s.slip)
    return dict(intent=s.intent,symbol=s.symbol,sector=s.sector,strategy=s.strategy,
                price=s.price,stop=s.stop,side=s.side,qty=qty,fees=fees,slip=s.slip,
                risk=risk,hold=s.price*qty+fees)


def proposed_size(book,s):
    bal = balances(book)
    nav = bal["nav"]
    short = s.side < 0
    variable = s.variable+(s.loan_cost if short else 0)
    unit = abs(s.price-s.stop)+s.slip+variable
    by_risk = max(0,nav*(25 if short else 50)//10000-s.fixed)//unit
    limits = [by_risk,nav*(5 if short else 10)//(100*s.price),s.liquidity,
              (bal["free"]-(nav+4)//5-s.fixed)//(s.price+variable)]
    if short:
        limits.append(s.borrow)
    qty = max(0,min(limits))//s.lot*s.lot
    return by_risk,qty
