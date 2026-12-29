"""04. Fuentes autorizadas y vistas históricas por hora de disponibilidad."""
from datetime import timedelta
import json
import re

from market import utc

SOURCES = {"SEC":{"10-K","10-Q"}, "ISSUER":{"earnings","guidance","call","calendar"},
           "FED":{"policy","calendar"}, "BLS":{"inflation","jobs","calendar"},
           "WIRE":{"news","sector"}, "AGENDA":{"coverage"}}
TIMES = ("event_at","published","received","available","expires")
FIELDS = {"id","revision","source","kind","symbol","text","numbers",*TIMES}
WINDOW = timedelta(minutes=30)


def strict_json(raw):
    def unique(pairs):
        result = {}
        for key,value in pairs:
            if key in result:
                raise ValueError("Clave JSON duplicada")
            result[key] = value
        return result

    def invalid(value):
        raise ValueError("Número JSON inválido")

    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def validate_doc(d):
    if type(d) is not dict or set(d)!=FIELDS:
        raise ValueError("Esquema de documento inválido")
    for key in ("id","symbol","kind","source",*TIMES):
        if not isinstance(d[key],str) or not 1<=len(d[key])<=100:
            raise ValueError(key)
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+",d["id"]) or not re.fullmatch(r"[A-Z0-9.-]{1,16}|[*]",d["symbol"]):
        raise ValueError("Identificador inválido")
    if d["kind"] not in SOURCES.get(d["source"],set()):
        raise ValueError("Fuente o categoría no autorizada")
    if d["source"] in ("BLS","FED","AGENDA") and d["symbol"]!="*":
        raise ValueError("La referencia macro debe ser global")
    if d["source"] in ("SEC","ISSUER") and d["symbol"]=="*":
        raise ValueError("Falta el emisor")
    if type(d["revision"])!=int or d["revision"]<1:
        raise ValueError("Revisión inválida")
    if not isinstance(d["text"],str) or not 1<=len(d["text"])<=100000:
        raise ValueError("Texto vacío o demasiado largo")
    if type(d["numbers"]) is not dict or len(d["numbers"])>12:
        raise ValueError("Datos estructurados inválidos")
    event,pub,received,available,expires = [utc(d[k]) for k in TIMES]
    if not pub<=received<=available<expires:
        raise ValueError("Cronología inválida")
    if d["kind"]=="calendar" and expires<=event+WINDOW:
        raise ValueError("Ventana de calendario incompleta")
    if d["kind"]!="calendar" and event>pub:
        raise ValueError("Hecho futuro")
    if d["kind"] in ("calendar","coverage") and d["numbers"]:
        raise ValueError("La agenda no anticipa resultados")


class Feed:
    def __init__(self,docs):
        seen = {}
        self.entries = []
        for doc in docs:
            validate_doc(doc)
            key = doc["id"],doc["revision"]
            if key in seen and seen[key]!=doc:
                raise ValueError("Versiones contradictorias")
            seen[key]=doc
        last = {}
        for (key,rev),d in sorted(seen.items()):
            identity = (d["source"],d["symbol"],d["kind"])
            available = utc(d["available"])
            if key in last and (identity!=last[key][0] or available<=last[key][1]):
                raise ValueError("Revisión inconsistente")
            last[key] = identity,available
            self.entries.append((available,utc(d["expires"]),d))

    def view(self,symbol,at):
        now = utc(at)
        latest = {}
        for start,end,d in self.entries:
            if start<=now and d["symbol"] in (symbol,"*"):
                latest[d["id"]] = end,d
        # Una corrección vencida no hace reaparecer la versión anterior.
        return [d for end,d in latest.values() if now<end]

    def calendar(self,symbol,at):
        active = self.view(symbol,at)
        now = utc(at)
        reasons = []
        if not any(d["kind"]=="coverage" for d in active):
            reasons.append("missing_calendar")
        for d in active:
            if d["kind"]=="calendar" and abs(utc(d["event_at"])-now)<=WINDOW:
                reasons.append(d["id"]+"@"+str(d["revision"]))
        return reasons
