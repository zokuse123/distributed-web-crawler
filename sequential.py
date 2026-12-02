"""Baseline 1: crawling sekuensial (satu proses)  &  Baseline 2: paralel lokal (multiprocessing, satu komputer)."""
import argparse, hashlib, json, multiprocessing as mp, threading, time
from pathlib import Path
from crawler_core import crawl_one, allowed

def _job(a): return crawl_one(*a)

def _ready(queue):
    import os, signal
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    queue.put(os.getpid())


def run(a):
    seen = set(a.seed)
    level = list(a.seed)
    ok = fail = 0
    pages = {}
    depth = 0
    setup_start = time.perf_counter()
    ready = mp.Queue() if a.procs > 1 else None
    pool = mp.Pool(a.procs, initializer=_ready, initargs=(ready,)) if a.procs > 1 else None
    if pool:
        for _ in range(a.procs):
            ready.get(timeout=30)
        ready.close()
        ready.join_thread()
    setup_s = time.perf_counter() - setup_start
    stop_sample = threading.Event()
    samples = []
    def sample():
        try:
            import psutil
            psutil.cpu_percent(None)
            while not stop_sample.wait(0.2):
                samples.append((psutil.cpu_percent(None), psutil.virtual_memory().percent))
        except ImportError:
            pass
    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    t0 = time.perf_counter()
    # Baseline memakai frontier per level dengan inti fetch/analisis yang sama.
    try:
        while level and depth <= a.max_depth:
            args = [(u, 10.0, a.cpu_work, a.slowdown) for u in level]
            rs = pool.map(_job, args, chunksize=1) if pool else [_job(x) for x in args]
            nxt = []
            for r in rs:
                if r["ok"]:
                    ok += 1
                    pages[r["url"]] = r
                    for l in r["links"]:
                        if l not in seen and len(seen) < a.max_pages and allowed(l, a.domains):
                            seen.add(l)
                            nxt.append(l)
                else: fail += 1
            level = nxt
            depth += 1
    except BaseException:
        stop_sample.set()
        sampler.join()
        if pool:
            pool.terminate()
            pool.join()
        raise
    el = time.perf_counter() - t0
    stop_sample.set()
    sampler.join()
    if pool:
        pool.close()
        pool.join()
    out = {"mode": "sequential" if a.procs == 1 else "local_parallel", "procs": a.procs, "total_time_s": round(el, 3),
           "pages_ok": ok, "pages_failed": fail, "throughput_pps": round(ok / el, 3),
           "status": "completed_with_errors" if fail else "completed", "success": fail == 0,
           "config": vars(a)}
    out["setup_time_s"] = round(setup_s, 4)
    out["cpu_avg_cluster"] = sum(x[0] for x in samples) / len(samples) if samples else None
    out["mem_avg_cluster"] = sum(x[1] for x in samples) / len(samples) if samples else None
    records = [{k: pages[u][k] for k in ("url", "status", "title", "words", "top", "sha", "bytes")} for u in sorted(pages)]
    out["content_digest"] = hashlib.sha256(json.dumps([(r["url"], r["sha"]) for r in records]).encode()).hexdigest()
    print(json.dumps({k: v for k,v in out.items() if k != "config"}))
    if a.out:
        with open(a.out, "x", encoding="utf-8") as f:
            json.dump(out, f, indent=1, ensure_ascii=False)
        with open(Path(a.out).with_suffix(".pages.jsonl"), "x", encoding="utf-8") as f:
            for u in sorted(pages): f.write(json.dumps({k: pages[u][k] for k in ("url","status","title","words","top","sha","bytes")}, ensure_ascii=False) + "\n")

    if getattr(a, "return_pages", False):
        out["_pages"] = records
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", nargs="+", required=True)
    p.add_argument("--domains", nargs="*")
    p.add_argument("--procs", type=int, default=1)
    p.add_argument("--max-depth", type=int, default=50)
    p.add_argument("--max-pages", type=int, default=100000)
    p.add_argument("--cpu-work", type=int, default=1)
    p.add_argument("--slowdown", type=float, default=1.0)
    p.add_argument("--out", default="")
    a = p.parse_args()
    if a.procs < 1 or a.max_depth < 0 or a.max_pages < len(set(a.seed)):
        p.error("procs harus positif; max-pages harus mencakup seed; depth tidak boleh negatif")
    if a.out:
        output = Path(a.out)
        if output.exists() or output.with_suffix(".pages.jsonl").exists():
            p.error("output sudah ada; gunakan nama baru agar hasil lama tidak tertimpa")
        output.parent.mkdir(parents=True, exist_ok=True)
    run(a)
