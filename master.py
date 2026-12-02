"""MASTER: antrean frontier, dispatch task, load balancing dinamis, deteksi kegagalan, pengumpulan hasil.

Arsitektur: pull-based. Worker meminta pekerjaan -> Master memberi 'task' (batch URL).
Mode:
  dynamic : antrean bersama + ukuran batch adaptif (EWMA throughput worker) + guided self-scheduling.
  static  : baseline tanpa LB; URL dipetakan permanen ke worker lewat crc32(url) % jumlah_worker, batch tetap.
"""
import argparse, collections, json, math, socket, statistics, threading, time, uuid, zlib
from pathlib import Path
from common import Channel, now, configure_listener
from crawler_core import allowed

class W:
    def __init__(self, idx, name, cores, ch, addr):
        self.idx, self.name, self.cores, self.ch, self.addr = idx, name, cores, ch, addr
        self.alive = True
        self.last_seen = now()
        self.rate = 0.0
        self.urls = 0
        self.tasks = 0
        self.busy = 0.0
        self.cpu = []
        self.mem = []
        self.completed_urls = set()
        self.ready = False
        self.fault_info = None
        self.t_join = now()
        self.t_left = None

class Master:
    def __init__(self, a):
        self.a = a
        self.lock = threading.RLock()
        self.queues = collections.defaultdict(collections.deque)
        self.seen = set()
        self.done = {}
        self.failed = {}
        self.workers = {}
        self.inflight = {}
        self.task_seq = 0
        self.events = []
        self.timeline = []
        self.t_start = None
        self.t_end = None
        self.finished = False
        self.started = False
        self.retries = 0
        self.requeued_tasks = 0
        self.task_timeouts = 0
        self.domains = a.domains or []
        self.t_listen = None
        self.abort_reason = None
        # ID baru per eksekusi Master mencegah Worker masuk lagi ke run yang sama.
        self.session_id = uuid.uuid4().hex
        for s in a.seed:
            self._add(s, 0)

    # ---------- antrean ----------
    def _key(self, url):
        if self.a.mode != "static":
            return "shared"
        idx = zlib.crc32(url.encode()) % self.a.expected_workers
        # URL baru tetap dapat dikerjakan setelah pemilik partisi mati.
        if any(w.idx == idx and not w.alive for w in self.workers.values()):
            return "shared"
        return idx
    def _add(self, url, depth, att=0):
        if url in self.seen: return
        self.seen.add(url)
        self.queues[self._key(url)].append({"url": url, "depth": depth, "att": att})
    def _requeue(self, item, why):
        item["att"] += 1
        if item["att"] > self.a.max_retries:
            self.failed[item["url"]] = why
            return False
        self.retries += 1
        self.queues["shared"].appendleft(item)
        return True
    def _qlen(self, key):
        return len(self.queues[key])

    # ---------- penjadwalan ----------
    def _batch_size(self, w, alive):
        a = self.a
        if a.mode == "static": return a.batch
        # EWMA memperkirakan banyak URL yang selesai dalam target durasi batch.
        n = max(a.min_batch, w.cores * 2) if w.rate <= 0 else int(w.rate * a.target_s)
        n = max(a.min_batch, min(a.max_batch, n))
        return max(1, min(n, math.ceil(self._qlen("shared") / max(1, alive))))

    def _stop_message(self, w):
        if not self.finished:
            return {"t": "stop", "session_id": self.session_id,
                    "status": "removed", "reason": "Worker telah dikeluarkan dari sesi"}
        status = "aborted" if self.abort_reason else ("completed_with_errors" if self.failed else "completed")
        return {"t": "stop", "session_id": self.session_id, "status": status,
                "success": status == "completed", "reason": self.abort_reason or ""}

    def get_task(self, w):
        with self.lock:
            if self.finished or not w.alive: return self._stop_message(w)
            w.ready = True
            alive = [x for x in self.workers.values() if x.alive]
            if not self.started:
                if len(alive) < self.a.expected_workers: return {"t": "wait"}
                if getattr(self.a, "managed", False) and not all(x.ready for x in alive):
                    return {"t": "wait"}
                self.started = True  # Gerbang sekali; kegagalan sebagian Worker ditangani lewat requeue.
            # Khusus eksperimen fault: pastikan task pertama benar-benar dipegang target.
            if self.task_seq == 0 and getattr(self.a, "first_slot", None) is not None and w.idx != self.a.first_slot:
                return {"t": "wait"}
            keys = [w.idx, "shared"] if self.a.mode == "static" else ["shared"]
            n = self._batch_size(w, len(alive))
            items = []
            for k in keys:
                while len(items) < n and self.queues[k]:
                    items.append(self.queues[k].popleft())
            if not items:
                if not self.inflight and all(not q for q in self.queues.values()):
                    self._finish()
                    return self._stop_message(w)
                return {"t": "wait"}
            if self.t_start is None: self.t_start = now()
            self.task_seq += 1
            tid = self.task_seq
            self.inflight[tid] = {"w": w.name, "items": {i["url"]: i for i in items}, "t0": now()}
            return {"t": "task", "id": tid, "items": [i["url"] for i in items]}

    def on_result(self, w, m):
        with self.lock:
            if self.finished or not w.alive:
                return
            if m.get("session_id", self.session_id) != self.session_id:
                return
            task = self.inflight.pop(m["id"], None)
            w.last_seen = now()
            if task is None: return  # hasil basi (task sudah di-requeue); abaikan
            w.tasks += 1
            w.busy += m["elapsed"]
            w.urls += len(m["results"])
            if m["elapsed"] > 0:
                r = len(m["results"]) / m["elapsed"]
                w.rate = r if w.rate <= 0 else 0.5 * w.rate + 0.5 * r
            for r in m["results"]:
                item = task["items"].get(r["url"])
                if item is None or r["url"] in self.done: continue
                if r["ok"]:
                    w.completed_urls.add(r["url"])
                    self.done[r["url"]] = {k: r[k] for k in ("url", "status", "title", "words", "top", "sha", "bytes")}
                    if item["depth"] < self.a.max_depth:
                        for l in r["links"]:
                            if len(self.seen) >= self.a.max_pages: break
                            if allowed(l, self.domains): self._add(l, item["depth"] + 1)
                    for ev in self.events:
                        ev["pending"].discard(r["url"])
                elif 400 <= r["status"] < 500:
                    self.failed[r["url"]] = r["err"]
                else:
                    self._requeue(item, r["err"])
            self._check_recovered()
            if not self.inflight and all(not q for q in self.queues.values()) and self.t_start:
                self._finish()

    def _check_recovered(self):
        for ev in self.events:
            if ev["pending"] & self.failed.keys():
                ev["recovery_status"] = "failed"
            if ev.get("t_recovered") is None and not ev["pending"]:
                ev["recovery_status"] = "recovered"
                ev["t_recovered"] = now()
                ev["recovery_s"] = round(ev["t_recovered"] - ev["t_detect"], 3)

    def _finish(self, reason=None):
        if self.finished: return
        # Abort dibedakan dari antrean yang selesai agar hasil parsial tidak dianggap sukses.
        self.abort_reason = reason
        self.finished = True
        self.t_end = now()

    # ---------- fault tolerance ----------
    def worker_failed(self, w, reason):
        with self.lock:
            if self.finished or not w.alive: return
            w.alive = False
            w.t_left = now()
            lost = []
            affected_tasks = 0
            for tid in [t for t, v in self.inflight.items() if v["w"] == w.name]:
                affected_tasks += 1
                for item in self.inflight.pop(tid)["items"].values():
                    if item["url"] not in self.done:
                        lost.append(item["url"])
                        self._requeue(item, "worker gagal")
                self.requeued_tasks += 1
            if self.a.mode == "static":  # pindahkan antrean milik worker mati
                q = self.queues[w.idx]
                while q: self.queues["shared"].append(q.popleft())
            ev = {"worker": w.name, "reason": reason, "last_seen": w.last_seen, "t_detect": now(),
                  "detect_delay_s": round(now() - w.last_seen, 3), "requeued_urls": len(lost), "pending": set(lost),
                  "t_recovered": None, "recovery_s": None,
                  "t_requeue": now(), "detected_wall_time": time.time(),
                  "affected_tasks": affected_tasks, "fault_observed": w.fault_info,
                  "simulation_to_detection_s": round(now()-w.fault_info["master_observed"],3) if w.fault_info else None,
                  "recovery_status": "pending"}
            self.events.append(ev)
            self._check_recovered()
            print(f"[FAULT] {w.name}: {reason}; {len(lost)} URL kehilangan pelaksana", flush=True)
            if self.started and not any(x.alive for x in self.workers.values()):
                self._finish("seluruh Worker terputus sebelum pekerjaan selesai")
        w.ch.close()

    def monitor(self):
        last_tl = 0
        while not self.finished:
            time.sleep(0.25)
            t = now()
            with self.lock:
                if self.finished:
                    break
                if not self.started and time.monotonic() - self.t_listen >= self.a.startup_timeout:
                    self._finish(f"startup timeout {self.a.startup_timeout}s: "
                                 f"Worker hidup {sum(w.alive for w in self.workers.values())}/"
                                 f"{self.a.expected_workers}")
                    break
                for w in list(self.workers.values()):
                    if w.alive and t - w.last_seen > self.a.hb_timeout:
                        threading.Thread(target=self.worker_failed, args=(w, "heartbeat timeout"), daemon=True).start()
                for tid, v in list(self.inflight.items()):
                    if t - v["t0"] > self.a.lease:  # task macet melebihi lease
                        self.inflight.pop(tid)
                        self.task_timeouts += 1
                        self.requeued_tasks += 1
                        for item in v["items"].values():
                            if item["url"] not in self.done: self._requeue(item, "lease timeout")
                if self.t_start and t - last_tl >= 1:
                    last_tl = t
                    self.timeline.append((round(t - self.t_start, 1), len(self.done), len(self.failed)))
                    if int(t - self.t_start) % 5 == 0:
                        print(f"[{t - self.t_start:6.1f}s] selesai={len(self.done)} gagal={len(self.failed)} "
                              f"antrean={sum(len(q) for q in self.queues.values())} inflight={len(self.inflight)} "
                              f"worker_hidup={sum(1 for x in self.workers.values() if x.alive)}", flush=True)

    # ---------- koneksi worker ----------
    def handle(self, sock, addr, registration=None, channel=None):
        ch = channel or Channel(sock)
        w = None
        try:
            m = registration or ch.recv()
            if m.get("t") != "register" or not isinstance(m.get("cores"), int) or m["cores"] < 1:
                raise ValueError("registrasi harus berisi nama dan jumlah proses positif")
            with self.lock:
                # Standby bukan peserta: tidak masuk workers, heartbeat, task, atau metrik.
                reason = None
                instance_id = m.get("instance_id")
                if self.finished:
                    reason = "sesi Master sudah berakhir"
                elif m.get("previous_session") == self.session_id:
                    reason = "Worker sudah mengikuti sesi ini; menunggu Master berikutnya"
                elif instance_id and any(getattr(x, "instance_id", None) == instance_id
                                         for x in self.workers.values()):
                    reason = "instance Worker sudah terdaftar pada sesi ini"
                elif self.started:
                    reason = "sesi sedang berjalan; peserta sudah dikunci"
                elif len(self.workers) >= self.a.expected_workers:
                    reason = "slot sesi penuh sesuai --expected-workers"
                if reason:
                    ch.send({"t": "standby", "session_id": self.session_id,
                             "reason": reason, "error": reason})
                    return
                idx = m.get("slot", len(self.workers)) if getattr(self.a, "managed", False) else len(self.workers)
                name = f"{m['name']}#{idx}"
                w = W(idx, name, m["cores"], ch, addr)
                w.instance_id = instance_id
                self.workers[name] = w
            print(f"[JOIN] {name} dari {addr[0]} cores={m['cores']} (total {len(self.workers)})", flush=True)
            ch.send({"t": "ok", "name": name, "session_id": self.session_id})
            while True:
                m = ch.recv()
                if m.get("session_id", self.session_id) != self.session_id:
                    continue
                if self.finished or not w.alive:
                    # Stop adalah balasan request, bukan heartbeat, agar respons tidak bergeser.
                    if m.get("t") == "request":
                        ch.send(self._stop_message(w))
                        break
                    continue
                w.last_seen = now()
                if m["t"] == "request":
                    ch.send(self.get_task(w))
                elif m["t"] == "result":
                    self.on_result(w, m)
                elif m["t"] == "fault":
                    w.fault_info = {"kind": m["kind"], "worker_wall_time": m.get("worker_wall_time"),
                                    "master_observed": now()}
                elif m["t"] == "hb":
                    with self.lock:
                        if not self.finished and w.alive and self.t_start is not None:
                            if m.get("cpu") is not None:
                                w.cpu.append(m["cpu"])
                            if m.get("mem") is not None:
                                w.mem.append(m["mem"])
        except Exception as e:
            if w and not self.finished:
                self.worker_failed(w, f"koneksi/protokol {addr[0]}: {type(e).__name__}: {e}")
            elif not self.finished:
                print(f"[KONEKSI] {addr}: {type(e).__name__}: {e}", flush=True)
                try:
                    ch.send({"t": "error", "error": str(e)})
                except OSError:
                    pass
        finally:
            ch.close()

    def serve(self):
        srv = socket.socket()
        configure_listener(srv)
        try:
            srv.bind((self.a.host, self.a.port))
            srv.listen(64)
        except OSError as e:
            srv.close()
            raise SystemExit(f"Listener Master {self.a.host}:{self.a.port} gagal: {e}. "
                             "Periksa alamat bind dan port yang sedang dipakai.")
        srv.settimeout(0.5)
        print(f"[MASTER] {self.a.mode} | menunggu {self.a.expected_workers} worker di {self.a.host}:{self.a.port}", flush=True)
        self.t_listen = time.monotonic()
        threading.Thread(target=self.monitor, daemon=True).start()
        while not self.finished:
            try: s, addr = srv.accept()
            except socket.timeout: continue
            threading.Thread(target=self.handle, args=(s, addr), daemon=True).start()
        time.sleep(1.5)  # beri waktu worker menerima 'stop'
        srv.close()
        # Tutup hanya koneksi milik eksperimen ini; tidak menghentikan proses Python lain.
        with self.lock:
            for w in self.workers.values():
                w.ch.close()
            self.report()
        return 1 if self.abort_reason or self.failed else 0

    # ---------- laporan ----------
    def report(self):
        a = self.a
        total = (self.t_end - self.t_start) if self.t_start else 0
        ws = []
        for w in self.workers.values():
            ws.append({"name": w.name, "cores": w.cores, "urls": w.urls, "tasks": w.tasks, "busy_s": round(w.busy, 3),
                       "util": round(w.busy / total, 3) if total else 0, "alive_at_end": w.alive,
                       "cpu_avg": round(statistics.mean(w.cpu), 1) if w.cpu else None,
                       "mem_avg": round(statistics.mean(w.mem), 1) if w.mem else None,
                       "cpu_samples": len(w.cpu), "memory_samples": len(w.mem),
                       "pages_ok": len(w.completed_urls)})
        urls = [x["urls"] for x in ws] or [0]
        busy = [x["busy_s"] for x in ws] or [0]
        mean = statistics.mean(urls)
        cv = (statistics.pstdev(urls) / mean) if mean else 0
        mb = statistics.mean(busy)
        ev = [{**{k: v for k, v in e.items() if k != "pending"}, "pending_urls": sorted(e["pending"])} for e in self.events]
        pending = sum(len(q) for q in self.queues.values()) + sum(len(v["items"]) for v in self.inflight.values())
        status = "aborted" if self.abort_reason else ("completed_with_errors" if self.failed else "completed")
        out = {"session_id": self.session_id, "status": status, "success": status == "completed", "abort_reason": self.abort_reason,
               "pages_pending": pending, "workers_registered": len(ws), "mode": a.mode, "workers": a.expected_workers, "total_time_s": round(total, 3), "pages_ok": len(self.done),
               "pages_failed": len(self.failed), "throughput_pps": round(len(self.done) / total, 3) if total else 0,
               "retries": self.retries, "requeued_tasks": self.requeued_tasks, "task_timeouts": self.task_timeouts,
               "imbalance_max_over_mean": round(max(urls) / mean, 3) if mean else 0, "cv_urls": round(cv, 3),
               "busy_max_over_mean": round(max(busy) / mb, 3) if mb else 0,
               "cpu_avg_cluster": round(statistics.mean([x["cpu_avg"] for x in ws if x["cpu_avg"] is not None]), 1) if any(x["cpu_avg"] is not None for x in ws) else None,
               "mem_avg_cluster": round(statistics.mean([x["mem_avg"] for x in ws if x["mem_avg"] is not None]), 1) if any(x["mem_avg"] is not None for x in ws) else None,
               "fault_events": ev, "per_worker": ws, "timeline": self.timeline,
               "config": {k: v for k, v in vars(a).items()}}
        self.last_report = out
        if a.out:
            with open(a.out, "x", encoding="utf-8") as f:
                json.dump(out, f, indent=1, ensure_ascii=False)
            with open(Path(a.out).with_suffix(".pages.jsonl"), "x", encoding="utf-8") as f:
                for u in sorted(self.done): f.write(json.dumps(self.done[u], ensure_ascii=False) + "\n")
        label = "DIBATALKAN" if self.abort_reason else ("SELESAI DENGAN ERROR" if self.failed else "SELESAI")
        if self.abort_reason:
            print(f"[DIBATALKAN] {self.abort_reason}; URL tertunda={pending}", flush=True)
        print(f"[{label}] {out['pages_ok']} halaman, gagal {out['pages_failed']}, {out['total_time_s']}s, "
              f"{out['throughput_pps']} halaman/s, imbalance={out['imbalance_max_over_mean']}", flush=True)

if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1 or "--interactive" in sys.argv:
        from console_master import main as console_main
        raise SystemExit(console_main())
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=9000)
    p.add_argument("--seed", nargs="+", required=True)
    p.add_argument("--domains", nargs="*")
    p.add_argument("--max-depth", type=int, default=50)
    p.add_argument("--max-pages", type=int, default=100000)
    p.add_argument("--mode", choices=["dynamic", "static"], default="dynamic")
    p.add_argument("--expected-workers", type=int, required=True)
    p.add_argument("--startup-timeout", type=float, default=180.0,
                   help="batas detik menunggu Worker lengkap sejak listener siap")
    p.add_argument("--batch", type=int, default=8, help="ukuran batch tetap (static)")
    p.add_argument("--min-batch", type=int, default=2)
    p.add_argument("--max-batch", type=int, default=64)
    p.add_argument("--target-s", type=float, default=2.0, help="target durasi per task (dynamic)")
    p.add_argument("--hb-timeout", type=float, default=5.0)
    p.add_argument("--lease", type=float, default=60.0)
    p.add_argument("--max-retries", type=int, default=3)
    p.add_argument("--out", default="")
    a = p.parse_args()
    if a.expected_workers < 1 or a.startup_timeout <= 0 or a.hb_timeout <= 0 or a.lease <= 0:
        p.error("expected-workers dan seluruh timeout harus positif")
    if not (1 <= a.min_batch <= a.max_batch) or a.batch < 1 or a.target_s <= 0:
        p.error("ukuran batch dan target-s tidak valid")
    if a.max_pages < len(set(a.seed)) or a.max_depth < 0 or a.max_retries < 0:
        p.error("max-pages harus mencakup seed; depth dan retries tidak boleh negatif")
    if a.out:
        output = Path(a.out)
        if output.exists() or output.with_suffix(".pages.jsonl").exists():
            p.error("output sudah ada; gunakan nama baru agar hasil lama tidak tertimpa")
        output.parent.mkdir(parents=True, exist_ok=True)
    raise SystemExit(Master(a).serve())
