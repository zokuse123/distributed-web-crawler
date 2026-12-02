"""Smoke lintas platform untuk dijalankan di Termux; tanpa Master/analisis/matplotlib.

Uji loopback memakai stub protokol, bukan bukti sesi dengan Master Windows.
--master IP[:port] menambahkan pemeriksaan TCP/HTTP Master nyata.
"""
import argparse
import datetime as dt
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import queue
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from common import Channel, configure_listener
from worker_platform import system_metrics, is_android, mp_context


def pool_ready(out):
    out.put(os.getpid())


def square(value):
    return value * value


class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        time.sleep(.8)  # Beri waktu heartbeat sesi benar-benar diterima stub.
        body = b"<html><title>Smoke lokal</title><p>crawler worker termux</p></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def protocol_smoke(folder):
    listener = socket.socket()
    configure_listener(listener)
    listener.bind(("127.0.0.1", 0))
    listener.listen(4)
    listener.settimeout(.3)
    http = ThreadingHTTPServer(("127.0.0.1", 0), Page)
    http.daemon_threads = True
    session_id = uuid.uuid4().hex
    closing = threading.Event()
    standby = threading.Event()
    lock = threading.Lock()
    channels = []
    threads = []
    state = dict(registry=False, registry_hb=0, session_hb=0, results=[], standby_again=False, errors=[])

    def handle(sock):
        ch = Channel(sock)
        channels.append(ch)
        try:
            hello = ch.recv()
            if hello.get("role") == "control":
                state["registry"] = True
                ch.send({"t": "managed", "version": "3.0"})
                started = False
                while not closing.is_set():
                    message = ch.recv()
                    if message["t"] == "registry_hb":
                        state["registry_hb"] += 1
                    elif message["t"] == "state" and message["state"] == "STANDBY":
                        if not started:
                            started = True
                            config = dict(procs=2, timeout=10., cpu_work=1, slowdown=1., hb_interval=.2,
                                          crash_after_tasks=0, hang_after_tasks=0, fault_kind=None)
                            ch.send({"t": "start", "session_id": session_id, "slot": 0, "worker_config": config})
                        else:
                            state["standby_again"] = True
                            standby.set()
                    elif message["t"] == "state" and message["state"] == "COMPLETED":
                        ch.send({"t": "end", "session_id": session_id})
                    elif message["t"] == "state" and message["state"] == "FAILED":
                        raise RuntimeError("proses sesi smoke gagal; lihat worker.log")
            elif hello.get("role") == "session":
                if hello.get("session_id") != session_id:
                    raise ValueError("ID sesi salah")
                ch.send({"t": "ok", "session_id": session_id, "name": "smoke#0"})
                sent = False
                while not closing.is_set():
                    message = ch.recv()
                    if message["t"] == "hb":
                        state["session_hb"] += 1
                    elif message["t"] == "request":
                        if not sent:
                            sent = True
                            ch.send({"t": "task", "id": 1, "items": [f"http://127.0.0.1:{http.server_port}/page/0"]})
                        else:
                            ch.send({"t": "stop", "status": "completed", "session_id": session_id})
                            return
                    elif message["t"] == "result":
                        if message.get("session_id") != session_id:
                            raise ValueError("hasil sesi salah")
                        state["results"] = message["results"]
            else:
                raise ValueError("role tidak dikenal")
        except (OSError, ValueError, RuntimeError) as e:
            if not closing.is_set() and not state["standby_again"]:
                state["errors"].append(str(e))
        finally:
            ch.close()

    def accept():
        while not closing.is_set():
            try:
                sock, _ = listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            thread = threading.Thread(target=handle, args=(sock,), daemon=True)
            thread.start()
            threads.append(thread)

    http_thread = threading.Thread(target=http.serve_forever, daemon=True)
    accept_thread = threading.Thread(target=accept, daemon=True)
    http_thread.start()
    accept_thread.start()
    child = None
    try:
        with (folder / "worker.log").open("w", encoding="utf-8") as log:
            child = subprocess.Popen([sys.executable, "-B", str(Path(__file__).with_name("worker.py")), "--managed",
                                     "--master", f"127.0.0.1:{listener.getsockname()[1]}"],
                                     stdout=log, stderr=subprocess.STDOUT)
            deadline = time.monotonic()+60
            while time.monotonic() < deadline:
                if standby.is_set() and state["registry_hb"] and state["session_hb"]:
                    break
                if child.poll() is not None or state["errors"]:
                    break
                time.sleep(.1)
            state["passed"] = bool(state["registry"] and state["registry_hb"] and state["session_hb"]
                                   and state["standby_again"] and len(state["results"]) == 1
                                   and state["results"][0]["ok"] and not state["errors"])
    finally:
        # Shutdown hanya dikirim ke proses Worker yang dibuat smoke ini.
        closing.set()
        for ch in channels:
            try:
                ch.send({"t": "shutdown"})
            except OSError:
                pass
        for ch in channels:
            ch.close()
        listener.close()
        http.shutdown()
        http.server_close()
        http_thread.join(3)
        accept_thread.join(3)
        for thread in threads:
            thread.join(3)
        if child:
            try:
                child.wait(15)
            except subprocess.TimeoutExpired:
                child.terminate()
                child.wait(5)
                state["forced_cleanup"] = True
                state["passed"] = False
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master", help="opsional IPv4:port Master nyata, default port9000")
    parser.add_argument("--http-port", type=int, default=8000)
    parser.add_argument("--output-parent", default=".", help="folder induk hasil baru")
    a = parser.parse_args()
    folder = Path(a.output_parent) / ("smoke_results_"+dt.datetime.now().strftime("%Y%m%d_%H%M%S_")+uuid.uuid4().hex[:6])
    folder.mkdir(parents=True)
    result = dict(python=sys.version, machine=platform.machine(), bits=struct.calcsize("P")*8,
                  platform=platform.platform(), android=is_android(), checks={})
    try:
        import worker, worker_supervisor, common, crawler_core, worker_platform
        result["checks"]["imports"] = True
        try:
            import psutil
            result["psutil_version"] = psutil.__version__
        except Exception as e:
            result["psutil_import_unavailable"] = f"{type(e).__name__}: {e}"
        system_metrics()
        time.sleep(.2)
        cpu, memory = system_metrics()
        result["system_metrics"] = dict(cpu_percent=cpu, memory_percent=memory)
        # Dua PID initializer membuktikan Pool benar-benar memiliki dua proses.
        context = mp_context()
        result["start_method"] = context.get_start_method()
        ready = context.Queue()
        pool = context.Pool(2, initializer=pool_ready, initargs=(ready,))
        try:
            pids = [ready.get(timeout=30) for _ in range(2)]
            event = context.Event()
            event.set()
            values = pool.map_async(square, [2, 3]).get(timeout=20)
            result["checks"]["multiprocessing_two"] = len(set(pids)) == 2 and values == [4, 9] and event.is_set()
            result["pool_pids"] = pids
        finally:
            pool.terminate()
            pool.join()
            ready.close()
            ready.join_thread()
        result["loopback_protocol"] = protocol_smoke(folder)
        result["checks"]["registry_heartbeat_crawl_standby"] = result["loopback_protocol"]["passed"]
        if a.master:
            host, port = a.master.rsplit(":", 1) if ":" in a.master else (a.master, "9000")
            for service_port in (int(port), a.http_port):
                with socket.create_connection((host, service_port), timeout=5):
                    pass
                result["checks"][f"master_tcp_{service_port}"] = True
            with urllib.request.urlopen(f"http://{host}:{a.http_port}/page/0", timeout=10) as response:
                result["checks"]["master_http"] = response.status == 200
        result["passed"] = all(result["checks"].values())
    except Exception as e:
        result["passed"] = False
        result["error"] = f"{type(e).__name__}: {e}"
    finally:
        (folder / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
        print("HASIL:", folder.resolve())
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
