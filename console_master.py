"""Terminal Master, registry persisten, dan orkestrasi eksperimen v3."""
import argparse
import datetime as dt
import hashlib
import json
import socket
import threading
import time
import uuid
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import psutil
from benchmark_report import VERSION, summarize, write_json
from common import Channel, now, configure_listener
from master import Master
from sequential import run as baseline
from testsite import H, TestHTTPServer


def timestamp():
    return dt.datetime.now().astimezone().isoformat()


def choose_ip():
    candidates = []
    stats = psutil.net_if_stats()
    for name, addresses in psutil.net_if_addrs().items():
        if not stats.get(name) or not stats[name].isup:
            continue
        for a in addresses:
            if a.family == socket.AF_INET and not a.address.startswith(("127.", "169.254.")):
                virtual = any(word in name.lower() for word in ("virtual", "vpn", "vbox", "vmware", "vethernet", "tailscale", "wsl"))
                candidates.append((name, a.address, virtual))
    print("\nAlamat jaringan aktif (pilih adapter Wi-Fi/Ethernet praktikum):")
    for i, (name, address, virtual) in enumerate(candidates, 1):
        print(f" {i}. {name}: {address}" + (" [virtual/VPN: periksa dahulu]" if virtual else ""))
    value = input("Nomor adapter atau IPv4 LAN manual: ").strip()
    if value.isdigit() and 1 <= int(value) <= len(candidates):
        return candidates[int(value)-1][1]
    socket.inet_aton(value)
    if value.startswith("127."):
        print("PERINGATAN: loopback hanya untuk validasi lokal, bukan laptop lain.")
    return value


class Coordinator:
    def __init__(self, lan_ip, port=9000, site_port=8000, root=None, environment="unverified"):
        self.lan_ip, self.port, self.site_port = lan_ip, port, site_port
        self.root = Path(root or ("results/benchmark_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]))
        self.root.mkdir(parents=True, exist_ok=False)
        self.environment = environment
        self.settings = dict(pages=300, delay=.05, words=1500, procs=2, cpu_work=1,
                             max_depth=300, startup_timeout=30.0, hb_timeout=5.0,
                             lease=60.0, timeout=10.0, fault_after=0, max_run_s=600.0)
        self.lock = threading.RLock()
        self.registry = {}
        self.current = None
        self.selected = {}
        self.rows = []
        self.closing = threading.Event()
        self.threads = []
        self.channels = set()
        self.server = None
        self.site = None
        self.site_thread = None

    @property
    def seed(self):
        return f"http://{self.lan_ip}:{self.site_port}/page/0"

    def workload(self):
        return {k: self.settings[k] for k in ("pages", "delay", "words", "max_depth", "cpu_work")} | {"seed": self.seed}

    def start_site(self):
        if self.site:
            self.site.shutdown()
            self.site.server_close()
            self.site_thread.join(5)
            self.site = None
        handler = type("BenchmarkSite", (H,), {"N": self.settings["pages"], "DELAY": self.settings["delay"], "WORDS_N": self.settings["words"]})
        self.site = TestHTTPServer((self.lan_ip, self.site_port), handler)
        self.site_port = self.site.server_address[1]
        self.site_thread = threading.Thread(target=self.site.serve_forever, daemon=True)
        self.site_thread.start()
        # Probe melalui URL LAN; tidak sekadar menganggap listener siap.
        with urllib.request.urlopen(self.seed, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError("website simulasi belum siap")

    def start(self):
        try:
            self.start_site()
            self.server = socket.socket()
            configure_listener(self.server)
            self.server.bind((self.lan_ip, self.port))
            self.server.listen(64)
            self.port = self.server.getsockname()[1]
            self.server.settimeout(.3)
            for target in (self.accept, self.watch_registry):
                thread = threading.Thread(target=target, daemon=True)
                thread.start()
                self.threads.append(thread)
        except Exception:
            self.close()
            raise
        print(f"MASTER {self.lan_ip}:{self.port} | Website siap: {self.seed}")
        print(f"Hasil baru: {self.root.resolve()} | environment={self.environment}")

    def accept(self):
        while not self.closing.is_set():
            try:
                sock, addr = self.server.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            thread = threading.Thread(target=self.handle, args=(sock, addr), daemon=True)
            self.threads.append(thread)
            thread.start()

    def handle(self, sock, addr):
        ch = Channel(sock)
        worker_id = None
        with self.lock:
            self.channels.add(ch)
        try:
            sock.settimeout(10)
            m = ch.recv()
            sock.settimeout(None)
            if m.get("role") == "session":
                with self.lock:
                    active = self.current
                    worker_id = m.get("worker_id")
                    slot = self.selected.get(worker_id)
                    accepted = active and m.get("session_id") == active.session_id and slot is not None
                if not accepted:
                    ch.send({"t": "error", "error": "sesi lama atau Worker bukan peserta"})
                    return
                m["slot"] = slot
                active.handle(sock, addr, m, ch)
                worker_id = None
                return
            if m.get("role") != "control":
                ch.send({"t": "error", "error": "Master interaktif memerlukan worker.py tanpa argumen atau --managed"})
                return
            worker_id = m["worker_id"]
            if not isinstance(m.get("cores"), int) or m["cores"] < 1:
                raise ValueError("kapasitas Worker tidak valid")
            with self.lock:
                old = self.registry.get(worker_id)
                if old and old["connected"]:
                    raise ValueError("ID Worker sudah terhubung")
                self.registry[worker_id] = dict(id=worker_id, hostname=m["name"], ip=addr[0],
                    procs=m["cores"], connected=True, state="STANDBY", last_seen=now(),
                    cpu=None, mem=None, channel=ch, session=None, last_heartbeat=None)
            ch.send({"t": "managed", "version": VERSION})
            while not self.closing.is_set():
                m = ch.recv()
                with self.lock:
                    record = self.registry[worker_id]
                    record["last_seen"] = now()
                    if m["t"] == "registry_hb":
                        record.update(cpu=m.get("cpu"), mem=m.get("mem"), last_heartbeat=now())
                    elif m["t"] == "state":
                        incoming = m.get("session_id")
                        if incoming == record["session"] or (incoming is None and record.get("ending")):
                            record.update(state=m["state"], session=incoming)
                            if incoming is None:
                                record["ending"] = False
        except (OSError, ValueError, KeyError) as e:
            if not self.closing.is_set() and worker_id:
                print(f"[REGISTRY] {worker_id[:8]}: {e}")
        finally:
            with self.lock:
                record = self.registry.get(worker_id)
                if record and record["channel"] is ch:
                    record.update(connected=False, state="DISCONNECTED")
                self.channels.discard(ch)
            ch.close()

    def watch_registry(self):
        while not self.closing.wait(.5):
            with self.lock:
                expired = [r["channel"] for r in self.registry.values() if r["connected"] and now()-r["last_seen"] > 8]
            for ch in expired:
                ch.close()

    def available(self):
        with self.lock:
            return sorted([r.copy() for r in self.registry.values() if r["connected"] and r["state"] == "STANDBY"
                           and now()-r["last_seen"] < 8 and r["procs"] >= self.settings["procs"]],
                          key=lambda r: (r["hostname"].casefold(), r["id"]))

    def status(self):
        with self.lock:
            records = sorted(self.registry.values(), key=lambda r: (r["hostname"], r["id"]))
            if self.current is None:
                print("Task/Hal.OK: sesi terakhir; 0 jika belum pernah ikut sesi.")
            print("No Hostname             IP              Proc Status        Task Hal.OK CPU%  Mem%  HB(s)")
            for i, r in enumerate(records, 1):
                w = None
                if self.current:
                    w = next((w for w in self.current.workers.values() if w.instance_id == r["id"]), None)
                state = "PROCESSING" if w and any(v["w"] == w.name for v in self.current.inflight.values()) else r["state"]
                if w and not w.alive:
                    state = "FAILED"
                display = lambda x: "N/A" if x is None else f"{x:.1f}"
                pages = len(w.completed_urls) if w else r.get("last_pages", 0)
                print(f"{i:2} {r['hostname'][:20]:20} {r['ip']:15} {r['procs']:4} {state:13} {w.tasks if w else r.get('last_tasks', 0):4} {pages:6} {display(r['cpu']):5} {display(r['mem']):5} {display(now()-r['last_heartbeat'] if r['last_heartbeat'] is not None else None)}")

    def select(self, count):
        candidates = self.available()
        if len(candidates) < count:
            raise ValueError(f"perlu {count} Worker standby sehat, tersedia {len(candidates)} (kapasitas >= {self.settings['procs']})")
        return candidates[:count]

    def save(self, row, scenario, repeat, records, participants):
        row.update(version=VERSION, scenario=scenario, repeat=repeat, run_id=uuid.uuid4().hex,
                   timestamp=timestamp(), environment=self.environment, workload=self.workload(),
                   participants=[{k: r[k] for k in ("id", "hostname", "ip", "procs")} for r in participants])
        row["content_digest"] = hashlib.sha256(json.dumps(sorted((r["url"],r["sha"]) for r in records)).encode()).hexdigest()
        row["workload_complete"] = row.get("pages_ok") == self.settings["pages"] and not row.get("pages_pending",0)
        if not row["workload_complete"] and row.get("success"):
            row.update(success=False, status="incomplete", abort_reason="jumlah halaman tidak sesuai workload")
        folder = "sequential" if scenario == "sequential" else ("local_parallel" if scenario.startswith("lp_") else
                 "load_balancing" if scenario.startswith("lb_") else "fault_tolerance" if scenario.startswith("fault_") else "scalability")
        target = self.root / folder / f"{scenario}_r{repeat}_{row['run_id'][:8]}.json"
        write_json(target, row)
        with target.with_suffix(".pages.jsonl").open("x", encoding="utf-8") as stream:
            for r in records:
                stream.write(json.dumps(r, ensure_ascii=False)+"\n")
        self.rows.append(row)
        summarize(self.root, self.rows, charts=False)
        return row

    def run_baseline(self, procs=1, repeat=1):
        print(f"[RUN] {'sequential' if procs == 1 else 'local parallel'}, proses={procs}")
        a = SimpleNamespace(seed=[self.seed], domains=[self.lan_ip], procs=procs,
                            max_depth=self.settings["max_depth"], max_pages=self.settings["pages"],
                            cpu_work=self.settings["cpu_work"], slowdown=1.0, out="", return_pages=True)
        try:
            row = baseline(a)
            records = row.pop("_pages")
        except (Exception, KeyboardInterrupt) as e:
            row = dict(success=False, status="aborted", total_time_s=None,
                       abort_reason=f"baseline dihentikan: {type(e).__name__}: {e}",
                       pages_ok=None, pages_failed=None)
            records = []
        row.update(workers=0, total_processes=procs)
        return self.save(row, "sequential" if procs == 1 else f"lp_p{procs}", repeat, records, [])

    def run_distributed(self, count, scenario=None, repeat=1, mode="dynamic", participants=None,
                        slowdown=1.0, fault=None, fault_all=False):
        scenario = scenario or f"dist_w{count}"
        participants = participants or self.select(count)
        if len(participants) != count or any(r["id"] not in {a["id"] for a in self.available()} for r in participants):
            raise ValueError("peserta tidak lagi standby/sehat")
        a = SimpleNamespace(seed=[self.seed], domains=[self.lan_ip], expected_workers=count,
                            mode=mode, batch=8, min_batch=2, max_batch=64, target_s=2.,
                            max_pages=self.settings["pages"], max_depth=self.settings["max_depth"],
                            hb_timeout=self.settings["hb_timeout"], lease=self.settings["lease"],
                            startup_timeout=self.settings["startup_timeout"], max_retries=3,
                            host=self.lan_ip, port=self.port, out="", managed=True, first_slot=0 if fault else None)
        run = Master(a)
        run.t_listen = now()
        beginning = now()
        with self.lock:
            self.current = run
            self.selected = {r["id"]: i for i,r in enumerate(participants)}
        monitor = threading.Thread(target=run.monitor, daemon=True)
        monitor.start()
        try:
            for i,r in enumerate(participants):
                config = dict(procs=self.settings["procs"], timeout=self.settings["timeout"],
                    cpu_work=self.settings["cpu_work"], slowdown=slowdown if i == count-1 else 1.,
                    hb_interval=.5, crash_after_tasks=0, hang_after_tasks=0, fault_kind=None)
                if fault and (fault_all or i == 0):
                    config["fault_kind"] = fault
                    config[f"{fault}_after_tasks"] = self.settings["fault_after"]
                with self.lock:
                    self.registry[r["id"]].update(state="CONNECTED", session=run.session_id, last_tasks=0, last_pages=0)
                r["channel"].send({"t": "start", "session_id": run.session_id, "slot": i, "worker_config": config})
            print(f"[RUN] {scenario} | ID={run.session_id[:8]} | peserta=" + ", ".join(r["hostname"] for r in participants))
            last = 0
            while not run.finished:
                if now()-beginning > self.settings["max_run_s"]:
                    with run.lock:
                        run._finish("batas waktu run terlampaui")
                if self.closing.wait(.1):
                    with run.lock:
                        run._finish("Master dihentikan")
                if now()-last > 1:
                    last = now()
                    with run.lock:
                        elapsed = now()-run.t_start if run.t_start else 0
                        active = sum(w.alive for w in run.workers.values())
                        print(f"  OK={len(run.done)}/{self.settings['pages']} gagal={len(run.failed)} elapsed={elapsed:.1f}s "
                              f"throughput={len(run.done)/elapsed if elapsed else 0:.1f}/s queue={sum(map(len,run.queues.values()))} "
                              f"inflight={len(run.inflight)} aktif={active} standby={len(self.available())} retry={run.retries}")
        except (OSError, KeyboardInterrupt) as e:
            with run.lock:
                run._finish(f"run dihentikan: {type(e).__name__}: {e}")
        finally:
            with run.lock:
                if not run.finished:
                    run._finish("run dibatalkan")
            # Biarkan request terakhir menerima stop; kemudian hentikan proses sesi via supervisor.
            time.sleep(.3)
            for r in participants:
                try:
                    with self.lock:
                        self.registry[r["id"]]["ending"] = True
                    r["channel"].send({"t": "end", "session_id": run.session_id})
                except OSError:
                    pass
            with run.lock:
                for w in run.workers.values():
                    w.ch.close()
            monitor.join(3)
            deadline = now()+15
            while now() < deadline:
                with self.lock:
                    pending = [r for r in participants if self.registry[r["id"]]["connected"] and self.registry[r["id"]]["state"] != "STANDBY"]
                if not pending:
                    break
                time.sleep(.1)
        with run.lock:
            run.report()
            row = run.last_report
            records = [run.done[k] for k in sorted(run.done)]
            row["setup_time_s"] = round((run.t_start or run.t_end)-beginning, 4)
            row["total_processes"] = count*self.settings["procs"]
            row["simulation"] = dict(slowdown=slowdown, fault=fault, fault_after=self.settings["fault_after"],
                                     fault_worker_ids=[r["id"] for i,r in enumerate(participants) if fault and (fault_all or i == 0)])
            row["standby_restored"] = not pending
            if not row["standby_restored"]:
                row.update(success=False, status="cleanup_failed", abort_reason="supervisor belum kembali standby")
            if fault and (not row["fault_events"] or not any(e.get("fault_observed") for e in row["fault_events"])):
                row.update(success=False, status="fault_not_triggered", abort_reason="simulasi fault tidak terpicu")
        with self.lock:
            for record in participants:
                worker = next((w for w in run.workers.values() if w.instance_id == record["id"]), None)
                self.registry[record["id"]].update(last_tasks=worker.tasks if worker else 0,
                                                   last_pages=len(worker.completed_urls) if worker else 0)
            self.current = None
            self.selected = {}
        return self.save(row, scenario, repeat, records, participants)

    def close(self):
        if self.closing.is_set():
            return
        self.closing.set()
        with self.lock:
            if self.current and not self.current.finished:
                with self.current.lock:
                    self.current._finish("shutdown Master")
            channels = list(self.channels)
            controls = [r["channel"] for r in self.registry.values() if r["connected"]]
        for ch in controls:
            try:
                ch.send({"t": "shutdown"})
            except OSError:
                pass
        for ch in channels:
            ch.close()
        if self.server:
            self.server.close()
        if self.site:
            self.site.shutdown()
            self.site.server_close()
            if self.site_thread:
                self.site_thread.join(5)
        for thread in self.threads:
            thread.join(3)


def number(prompt, default, minimum=1, cast=int):
    value = input(f"{prompt} [{default}]: ").strip()
    value = cast(value) if value else default
    if value < minimum:
        raise ValueError(f"nilai minimal {minimum}")
    return value


def suite(c, repetitions=1, subset=False, continue_on_error=False, scalability_only=False):
    count = len(c.available())
    if count < 9 and not subset:
        raise ValueError("rangkaian lengkap memerlukan 9 Worker standby; pilih menunggu atau subset secara eksplisit")
    plan = [("sequential",0), ("local_parallel",0)] + [(f"dist_w{n}",n) for n in (1,2,4,6,9)]
    plan += [("lb_static",min(9,count)), ("lb_dynamic",min(9,count)), ("fault_crash",min(9,count)), ("fault_hang",min(9,count))]
    if scalability_only:
        plan = [(f"dist_w{n}",n) for n in (1,2,4,6,9)]
    for name,n in plan:
        for r in range(1,repetitions+1):
            print(f"\n=== {name}, ulangan {r}/{repetitions} ===")
            if (n > count or (name.startswith(("lb_","fault_")) and n < 2)):
                c.save(dict(status="skipped",success=False,abort_reason="Worker tidak cukup untuk skenario", total_time_s=None),name,r,[],[])
                print("SKIPPED: jumlah Worker tidak cukup")
                continue
            try:
                if name == "sequential":
                    row = c.run_baseline(1,r)
                elif name == "local_parallel":
                    row = c.run_baseline(c.settings["procs"],r)
                else:
                    row = c.run_distributed(n,name,r, mode="static" if name == "lb_static" else "dynamic",
                        slowdown=4 if name.startswith("lb_") else 1, fault=name[6:] if name.startswith("fault_") else None)
            except Exception as e:
                row = c.save(dict(status="failed",success=False,abort_reason=f"{type(e).__name__}: {e}",total_time_s=None),name,r,[],[])
            if not row["success"] and not continue_on_error:
                if input("Skenario gagal. Lanjutkan? [y/N]: ").lower() != "y":
                    print("Rangkaian dihentikan, hasil parsial tetap tersimpan")
                    return
    summarize(c.root,c.rows)
    print(f"Ringkasan: {sum(r['success'] for r in c.rows)} sukses / {len(c.rows)} run; lihat {c.root}")


MENU = """
1. Daftar dan status Worker
2. Sequential Processing
3. Local Parallel Processing
4. Distributed Processing
5. Scalability Testing otomatis
6. Static vs Dynamic Load Balancing
7. Fault Tolerance Testing
8. Jalankan Semua Pengujian
9. Lihat Hasil dan Grafik
10. Pengaturan Pengujian
0. Keluar
"""


def menu(c):
    while True:
        print(MENU)
        try:
            choice = input("Pilih: ").strip()
            if choice == "0":
                return
            if choice == "1":
                c.status()
            elif choice == "2":
                c.run_baseline(1)
            elif choice == "3":
                c.run_baseline(number("Proses",c.settings["procs"]))
            elif choice == "4":
                c.run_distributed(number("Jumlah Worker",len(c.available()) or 1))
            elif choice == "5":
                reps = number("Pengulangan",1)
                subset = False
                if len(c.available()) < 9:
                    subset = input("Worker kurang dari 9. Jalankan subset dan catat sisanya SKIPPED? [y/N]: ").lower() == "y"
                    if not subset:
                        continue
                suite(c,reps,subset,scalability_only=True)
            elif choice == "6":
                n = number("Jumlah Worker (minimal 2)",min(9,len(c.available())),2)
                participants = c.select(n)
                for mode in ("static","dynamic"):
                    c.run_distributed(n,"lb_"+mode,mode=mode,participants=participants,slowdown=4)
            elif choice == "7":
                n = number("Jumlah Worker (minimal 2)",min(9,len(c.available())),2)
                participants = c.select(n)
                for kind in ("crash","hang"):
                    c.run_distributed(n,"fault_"+kind,participants=participants,fault=kind)
            elif choice == "8":
                mode = input("1 Quick (1x), 2 Full (3x), 3 Custom [1]: ").strip()
                reps = 3 if mode == "2" else number("Pengulangan",1) if mode == "3" else 1
                subset = False
                while len(c.available()) < 9:
                    answer = input(f"Worker sehat {len(c.available())}/9. [w] Tunggu, [s] subset, lainnya batal: ").lower()
                    if answer == "s":
                        subset = True
                        break
                    if answer != "w":
                        break
                    time.sleep(2)
                else:
                    answer = "ready"
                if subset or len(c.available()) >= 9:
                    suite(c,reps,subset)
            elif choice == "9":
                summarize(c.root,c.rows)
                print(f"Buka {c.root.resolve()}/summary.md dan charts/")
            elif choice == "10":
                settings = c.settings.copy()
                for key in settings:
                    value = settings[key]
                    minimum = 0 if key in ("delay","max_depth","fault_after") else .01 if isinstance(value,float) else 1
                    settings[key] = number(key,value,minimum,float if isinstance(value,float) else int)
                old = c.settings.copy()
                c.settings = settings
                try:
                    c.start_site()
                except Exception:
                    c.settings = old
                    c.start_site()
                    raise
                print("Pengaturan diperbarui; gunakan baseline baru untuk workload baru")
            else:
                print("Pilihan tidak dikenal")
        except (ValueError,OSError,RuntimeError) as e:
            print(f"[ERROR] {e}")
        except KeyboardInterrupt:
            print("\nKembali/keluar dari menu dengan 0; pengujian yang terinterupsi disimpan sebagai gagal")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interactive",action="store_true")
    parser.add_argument("--lan-ip")
    parser.add_argument("--port",type=int,default=9000)
    parser.add_argument("--site-port",type=int,default=8000)
    parser.add_argument("--output-root")
    parser.add_argument("--plan",choices=("all","scalability"))
    parser.add_argument("--repetitions",type=int,default=1)
    parser.add_argument("--wait-workers",type=float,default=60)
    parser.add_argument("--allow-subset",action="store_true")
    parser.add_argument("--continue-on-error",action="store_true")
    parser.add_argument("--environment",choices=("unverified","local_validation","physical_declared"),default="unverified")
    a = parser.parse_args()
    c = None
    exit_code = 0
    try:
        ip = a.lan_ip or choose_ip()
        c = Coordinator(ip,a.port,a.site_port,a.output_root,a.environment)
        c.start()
        if a.plan:
            if a.repetitions < 1 or a.wait_workers < 0:
                raise ValueError("repetitions harus positif dan wait-workers tidak negatif")
            deadline = now()+a.wait_workers
            while len(c.available()) < 9 and now() < deadline:
                time.sleep(.2)
            suite(c,a.repetitions,a.allow_subset,a.continue_on_error,a.plan == "scalability")
            exit_code = 0 if c.rows and all(r["success"] for r in c.rows) else 1
        else:
            menu(c)
    except (OSError,ValueError,EOFError,KeyboardInterrupt) as e:
        exit_code = 1
        print(f"[STOP] {e}. Port konflik tidak dihentikan otomatis; pilih port/IP lain.")
    finally:
        if c:
            c.close()

    return exit_code
