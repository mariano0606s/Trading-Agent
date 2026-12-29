"""Medir validación y escaneo locales de paneles de 21 sesiones."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import time
import tomllib
import tracemalloc
import numpy as np
from market import close,window
from scanner import scan
from validator import validate


def measure(size,n):
    day=date(2024,3,11)
    cfg=tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    rows=[]
    for i in range(size):
        for d in window(day):
            ts=close(d).isoformat()
            rows.append(dict(row=len(rows)+1,asset_id=str(i),symbol=f"SIM{i}",session=str(d),
                             status="active",open=20,low=19,high=21,close=20,bid=19.99,ask=20.01,
                             volume=3000000,market_cap=3e9,adjusted_close=20,split=1,dividend=0,
                             event_at=ts,published_at=ts,received_at=ts,available_at=ts))

    def batch(submitted):
        start=time.perf_counter()
        results=scan(*validate(rows,close(day),60),day,cfg)
        if sum(x["accepted"] for x in results)!=size:
            raise RuntimeError("Panel incompleto")
        return (start-submitted)*1000,(time.perf_counter()-start)*1000

    batch(time.perf_counter())
    start=time.perf_counter()
    cpu=time.process_time()
    with ThreadPoolExecutor(1) as pool:
        jobs=[pool.submit(batch,time.perf_counter()) for _ in range(n)]
        queue,service=zip(*(j.result() for j in jobs))
    cpu=time.process_time()-cpu
    elapsed=time.perf_counter()-start
    tracemalloc.start()
    try:
        batch(time.perf_counter())
        peak=tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    def summary(values):
        return dict(zip(("p50","p95","p99"),np.percentile(values,[50,95,99]).round(2).tolist()))
    return dict(assets=size,batches=n,workers=1,service_ms=summary(service),queue_ms=summary(queue),
                cpu_seconds=round(cpu,3),wall_seconds=round(elapsed,3),python_peak_bytes=peak)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--batches",type=int,default=100)
    args=parser.parse_args()
    if args.batches<1:
        parser.error("Se requiere al menos un lote")
    for size in (50,100,500):
        print(json.dumps(measure(size,args.batches)),flush=True)
