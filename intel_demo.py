"""Agenda y documentos ficticios. Horarios prefijados sin consultar operaciones."""
from datetime import timedelta
from market import utc


def documents(rows):
    first = utc(rows[0]["end"])-timedelta(days=1)
    last = utc(rows[-1]["end"])+timedelta(days=1)
    docs = []

    def add(source,kind,symbol,text,start,expiry,event=None,numbers=None):
        docs.append(dict(id=f"sim-{len(docs):03}",revision=1,source=source,kind=kind,
                         symbol=symbol,text=text,event_at=(event or start).isoformat(),
                         published=start.isoformat(),received=start.isoformat(),
                         available=start.isoformat(),expires=expiry.isoformat(),
                         numbers=numbers or {}))

    add("AGENDA","coverage","*","Calendario sintético disponible",first,last)
    def time(day):
        return utc(rows[day*26+9]["end"])
    hour = timedelta(hours=1)
    add("ISSUER","calendar","SIM","Resultados programados",first,last,time(8))
    add("FED","calendar","*","Decisión programada",first,last,time(17))
    add("BLS","inflation","*","Inflation: 2.5 %",time(2),time(2)+hour,
        numbers={"inflation":{"value":"2.5","unit":"%"}})
    add("ISSUER","earnings","SIM","EPS: 1.25 USD/share",time(8),time(8)+2*hour,
        numbers={"eps":{"value":"1.25","unit":"USD/share"}})
    add("ISSUER","guidance","SIM","Guidance EPS: 0.90 USD/share",time(5),time(5)+hour,
        numbers={"guidance_eps":{"value":"0.90","unit":"USD/share"}})
    add("WIRE","news","SIM","Supply disruption at factory",time(4),time(4)+hour)
    add("WIRE","sector","SIM","Investigación por fraude y crisis de liquidez",time(11),time(11)+hour)
    add("SEC","10-Q","SIM","Routine quarterly report published\nRevenue: 850000 USD",
        time(12),time(12)+hour,numbers={"revenue":{"value":"850000","unit":"USD"}})
    add("ISSUER","call","SIM","Datos por confirmar",time(18),time(18)+hour)
    add("FED","policy","*","Policy rate: 4.5 %",time(17),time(17)+hour,
        numbers={"policy_rate":{"value":"4.5","unit":"%"}})
    add("BLS","jobs","*","Jobs: 15000 persons",time(20),time(20)+hour,
        numbers={"jobs":{"value":"15000","unit":"persons"}})
    add("SEC","10-K","SIM","Profit warning and earnings decline",time(25),time(25)+hour)
    return docs
