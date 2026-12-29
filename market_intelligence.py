"""04. Clasificación por documento y consulta histórica sin acceso a ejecución."""
from collections import Counter
from datetime import timedelta
import json
import math
import re

from intel_facts import extract,validate_response,source_ref
from intel_feed import Feed
from market import utc
from protocol import fingerprint

# Corpus de ingeniería, sin precios, etiquetas de retorno ni ajuste sobre el ensayo.
TRAINING = {
    "risk": ["profit warning guidance cut earnings decline","investigation fraud liquidity crisis",
             "factory shutdown supply disruption recall","default debt bankruptcy filing",
             "suspensión producción retirada producto","reducción previsiones caída beneficios",
             "investigación fraude crisis liquidez","impago deuda quiebra alerta"],
    "routine": ["ordinary annual meeting agenda","regular conference presentation scheduled",
                "unchanged forecast stable results","routine quarterly report published",
                "junta anual ordinaria agenda","conferencia habitual presentación programada",
                "previsiones estables sin cambios","informe trimestral ordinario publicado"]}
MODEL = "nb-"+fingerprint(TRAINING)[:12]
LATENCY = timedelta(seconds=1)
MATERIAL = {"earnings","guidance","policy","inflation","jobs"}


def words(text):
    return re.findall(r"[^\W\d_]+",text.casefold())


class Classifier:
    def __init__(self):
        self.counts = {k:Counter(words(" ".join(examples))) for k,examples in TRAINING.items()}
        self.vocabulary = set().union(*self.counts.values())

    def predict(self,text):
        # Ignorar términos fuera del vocabulario y limitar repeticiones.
        terms = sorted(set(words(text)) & self.vocabulary)
        if len(terms)<2:
            return "unknown"
        scores = {}
        for label,counts in self.counts.items():
            denom = counts.total()+len(self.vocabulary)
            scores[label] = sum(math.log((counts[t]+1)/denom) for t in terms)
        if abs(scores["risk"]-scores["routine"])<math.log(2):
            return "unknown"
        return max(scores,key=scores.get)


class Intelligence:
    def __init__(self,docs,responses=None):
        self.feed = Feed(docs)
        self.classifier = Classifier()
        self.cache = {}
        self.responses = responses
        if responses is not None and not isinstance(responses,dict):
            raise ValueError("Se requiere un mapa de respuestas por documento")

    def analyze(self,d):
        key = source_ref(d)["digest"]
        if key not in self.cache:
            base = extract(d)
            if self.responses is None:
                generated = utc(d["available"])+LATENCY
                candidate = base|dict(model=MODEL,inference=self.classifier.predict(d["text"]),
                                      generated=generated.isoformat())
                raw = json.dumps(candidate)
            else:
                raw = self.responses.get(key)
                if not isinstance(raw,dict) or set(raw)!={"received","payload"}:
                    raise ValueError("Respuesta ausente")
                generated = utc(raw["received"])
                raw = json.dumps(raw["payload"])
            checked = validate_response(raw,d,generated)
            self.cache[key]=checked|{"usable_at":generated.isoformat()}
        return self.cache[key]

    def context(self,symbol,at):
        now = utc(at)
        calendar = self.feed.calendar(symbol,now)
        news,model,refs = [],[],[]
        for d in self.feed.view(symbol,now):
            if d["kind"] in ("coverage","calendar"):
                continue
            ref = source_ref(d)
            key = ref["digest"]
            item = dict(ref=ref)
            try:
                item.update(extract(d))
            except ValueError:
                news.append([key,"invalid_fact"])
                refs.append(item)
                continue
            if d["kind"] in MATERIAL:
                news.append([key,d["kind"]])
            try:
                response = self.analyze(d)
                if utc(response["usable_at"])>now:
                    model.append([key,"unavailable"])
                else:
                    item.update({k:response[k] for k in ("model","inference","generated","usable_at")})
                    if response["inference"]!="routine":
                        model.append([key,response["inference"]])
            except (ValueError,TypeError,OverflowError):
                model.append([key,"unavailable"])
            refs.append(item)
        return dict(at=now.isoformat(),symbol=symbol,calendar=calendar,news=news,model=model,documents=refs)
