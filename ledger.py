"""Libro de simulación. Todos los importes monetarios son centavos USD."""
from fractions import Fraction


def amount(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Importe entero positivo requerido")


def new_book(cash, profile="CASH"):
    amount(cash)
    if profile not in ("CASH", "BORROW_SIM"):
        raise ValueError("Perfil de simulación inválido")
    return dict(profile=profile, settled=cash, pending={}, positions={}, orders={},
                exits=[], mode="NORMAL", units=str(cash), high="1", day="1", week="1")


def balances(book):
    long = short = locked = proceeds = 0
    for pos in book["positions"].values():
        value = pos["qty"]*pos["mark"]
        if pos["side"] == 1:
            long += value
        else:
            short += value
            basis = pos.get("basis",pos["price"]*pos["qty"])
            proceeds += basis
            locked += max(basis,value)
    reserved = sum(o["hold"] for o in book["orders"].values())
    pending = sum(book["pending"].values())
    settled = book["settled"]
    accrued = sum(book.get("accrued",{}).values())
    nav = settled+pending+long+proceeds-short-accrued
    return dict(nav=nav,settled=settled,pending=pending,collateral=locked,
                restricted_proceeds=proceeds,reserved=reserved,accrued=accrued,free=settled-locked-reserved-accrued,
                gross=long+short,net=long-short,short=short)


def unit_value(book):
    return balances(book)["nav"]/Fraction(book["units"])


def flow(book, cents):
    if type(cents) is not int:
        raise ValueError("Flujo inválido")
    amount(abs(cents))
    before = unit_value(book)
    bal = balances(book)
    if before <= 0 or bal["nav"]+cents <= 0 or (cents < 0 and bal["free"] < -cents):
        raise ValueError("Flujo sin fondos libres")
    book["units"] = str(Fraction(book["units"])+cents/before)
    book["settled"] += cents


def enter(book, order):
    # Solo tras la revisión de una reserva. Las comisiones se provisionan al abrir.
    symbol = order["symbol"]
    if symbol in book["positions"] or order["side"] not in (-1,1):
        raise ValueError("Posición incompatible")
    if order["side"] == -1 and book["profile"] != "BORROW_SIM":
        raise ValueError("Corto prohibido")
    amount(order["qty"])
    amount(order["price"])
    cost = order["fees"]
    if cost < 0 or order["price"]*order["qty"]+cost > balances(book)["free"]:
        raise ValueError("Saldo insuficiente")
    book["settled"] -= cost
    if order["side"] == 1:
        book["settled"] -= order["qty"]*order["price"]
    book["positions"][symbol] = dict(order,mark=order["price"])


def request_exit(book, symbol):
    if symbol not in book["positions"] or symbol in book["exits"]:
        raise ValueError("Sin posición disponible")
    book["exits"].append(symbol)


def confirm_exit(book, symbol, price, settlement):
    amount(price)
    if symbol not in book["exits"] or settlement in book["pending"]:
        raise ValueError("Salida no reservada o duplicada")
    pos = book["positions"].pop(symbol)
    book["exits"].remove(symbol)
    proceeds = price*pos["qty"]
    if pos["side"] == -1:
        proceeds = (pos["price"]-price)*pos["qty"]
    if proceeds < 0:
        book["settled"] += proceeds
    else:
        book["pending"][settlement] = proceeds


def settle(book, settlement):
    book["settled"] += book["pending"].pop(settlement)
