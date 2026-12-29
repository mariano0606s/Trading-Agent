"""Hechos documentales y frontera estricta para respuestas JSON no confiables."""
from decimal import Decimal
import re
from intel_feed import strict_json,validate_doc
from market import utc
from protocol import fingerprint

# Las cifras se intercambian como decimales ASCII sin separador de miles.
UNITS = {"revenue":"USD","eps":"USD/share","guidance_eps":"USD/share",
         "inflation":"%","policy_rate":"%","jobs":"persons","change":"%"}
LABELS = {"revenue":"revenue","ingresos":"revenue","eps":"eps","bpa":"eps",
          "guidance eps":"guidance_eps","previsión bpa":"guidance_eps",
          "inflation":"inflation","inflación":"inflation","policy rate":"policy_rate",
          "tasa objetivo":"policy_rate","jobs":"jobs","empleos":"jobs",
          "change":"change","variación":"change"}
NUMBER = r"-?(?:0|[1-9][0-9]{0,15})(?:[.][0-9]{1,6})?"
LINE = re.compile(r"([^:=\n]{1,32})\s*[:=]\s*("+NUMBER+r")\s*(USD/share|USD|%|persons)")
TAGS = {"risk","routine","unknown"}


def source_ref(d):
    return {k:d[k] for k in ("id","revision","source","kind","symbol","event_at",
                              "published","received","available","expires")}|{"digest":fingerprint(d)}


def extract(d):
    validate_doc(d)
    if d["kind"] in ("calendar","coverage"):
        raise ValueError("No es un documento de hechos")
    ref = source_ref(d)
    found = {}
    for line in d["text"].splitlines():
        m = LINE.fullmatch(line.strip())
        if not m:
            continue
        label,value,unit = m.groups()
        key = LABELS.get(label.strip().lower())
        if not key:
            continue
        if unit!=UNITS[key] or (key in found and Decimal(found[key][0])!=Decimal(value)):
            raise ValueError("Texto contradictorio")
        found[key]=(value,line.strip())
    facts = []
    for key,record in sorted(d["numbers"].items()):
        if key not in UNITS or type(record) is not dict or set(record)!={"value","unit"}:
            raise ValueError("Métrica no admitida")
        value = record["value"]
        if (type(value) is not str or not re.fullmatch(NUMBER,value)
                or record["unit"]!=UNITS[key] or (key=="jobs" and "." in value)):
            raise ValueError("Número o unidad inválidos")
        if key not in found or Decimal(found[key][0])!=Decimal(value):
            raise ValueError("Cifra sin respaldo")
        facts.append(dict(metric=key,value=value,unit=UNITS[key],evidence=found[key][1],ref=ref))
    return dict(ref=ref,facts=facts,unknown=sorted(set(found)-set(d["numbers"])))


def validate_response(raw,d,at):
    # No se interpreta texto libre como acción ni se aceptan herramientas o URLs.
    if not isinstance(raw,(str,bytes)) or len(raw)>65536:
        raise ValueError("Respuesta inválida")
    data = strict_json(raw)
    fields = {"ref","facts","unknown","inference","generated","model"}
    if type(data) is not dict or set(data)!=fields:
        raise ValueError("Contrato inválido")
    if not isinstance(data["model"],str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",data["model"]):
        raise ValueError("Modelo inválido")
    if type(data["inference"]) is not str or data["inference"] not in TAGS:
        raise ValueError("Inferencia no admitida")
    if not isinstance(data["generated"],str) or not utc(d["available"])<=utc(data["generated"])<=utc(at)<utc(d["expires"]):
        raise ValueError("Respuesta no disponible o vencida")
    expected = extract(d)
    if fingerprint({k:data[k] for k in expected})!=fingerprint(expected):
        raise ValueError("Fuente o hechos alterados")
    return data
