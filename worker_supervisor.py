"""Supervisor persisten; koneksi registry tidak menggantikan heartbeat sesi."""
import argparse
import multiprocessing as mp
import os
import queue
import random
import signal
import socket
import threading
import time
import uuid
from types import SimpleNamespace

from common import Channel
from worker_platform import (system_metrics, process_library, mp_context,
                             isolate_session, terminate_session_group, warn_once)


def execute_session(config, endpoint, identity, hostname, cancel):
    from worker import _session
    isolate_session()
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    a = SimpleNamespace(name=hostname, persistent=True, **config["worker_config"])
    try:
        _session(a, *endpoint, identity, {"last_session": None}, cancel,
                 {"role": "session", "worker_id": identity,
                  "session_id": config["session_id"], "slot": config["slot"]})
    except (OSError, ValueError, RuntimeError) as e:
        print(f"[SESSION] {type(e).__name__}: {e}", flush=True)
        if not cancel.is_set():
            raise SystemExit(1)


def stop_child(child, cancel):
    if child is None:
        return
    cancel.set()
    child.join(8)
    if child.is_alive():
        # Hanya subtree proses sesi yang dibuat supervisor ini.
        psutil = process_library()
        descendants = []
        if psutil is not None:
            try:
                descendants = psutil.Process(child.pid).children(recursive=True)
            except Exception as e:
                warn_once("enumerasi child /proc", e)
        group_stopped = terminate_session_group(child.pid)
        for process in reversed(descendants):
            try:
                process.terminate()
            except Exception as e:
                warn_once("cleanup child", e)
        child.terminate()
        child.join(5)
        if child.is_alive():
            child.kill()  # PID child yang dibuat sendiri, bukan proses Python lain.
            child.join(3)
        if child.is_alive():
            raise RuntimeError("child belum berhenti; reconnect dibatalkan")
        if psutil is not None and descendants:
            try:
                psutil.wait_procs(descendants, timeout=3)
            except Exception as e:
                warn_once("menunggu child", e)
        if psutil is None and not group_stopped:
            print("[CLEANUP] child utama berhenti; subtree tidak dapat diverifikasi", flush=True)
    child.close()


def supervise(host, port, hostname, procs=2, identity=None, shutdown=None):
    identity = identity or uuid.uuid4().hex
    shutdown = shutdown or threading.Event()
    print(f"[STANDBY] {hostname} -> {host}:{port}; kapasitas={procs}; Ctrl+C keluar", flush=True)
    while not shutdown.is_set():
        ch = None
        child = None
        cancel = None
        threads = []
        closed = threading.Event()
        active = None
        completed = False
        try:
            sock = socket.create_connection((host, port), timeout=5)
            ch = Channel(sock)
            ch.send({"t": "register", "role": "control", "worker_id": identity,
                     "name": hostname, "cores": procs, "version": "3.0"})
            reply = ch.recv()
            if reply.get("t") != "managed":
                raise ConnectionError("Master bukan coordinator v3; gunakan pasangan versi yang sama")
            sock.settimeout(None)
            inbox = queue.Queue()

            def receive():
                try:
                    while not closed.is_set():
                        inbox.put(ch.recv())
                except (OSError, ValueError) as e:
                    inbox.put({"t": "disconnected", "error": str(e)})

            def heartbeat():
                system_metrics()
                while not closed.wait(1):
                    cpu, memory = system_metrics()
                    try:
                        ch.send({"t": "registry_hb", "cpu": cpu, "mem": memory})
                    except OSError:
                        ch.close()
                        return

            for target in (receive, heartbeat):
                thread = threading.Thread(target=target, daemon=True)
                thread.start()
                threads.append(thread)
            print(f"[CONNECTED] registry {hostname}, ID={identity[:8]}", flush=True)
            ch.send({"t": "state", "state": "STANDBY", "session_id": None})
            print("[STANDBY] menunggu pilihan pengujian Master", flush=True)
            while not shutdown.is_set():
                if child is not None and not child.is_alive() and not completed:
                    code = child.exitcode
                    state = "FAILED" if code else "COMPLETED"
                    print(f"[{state}] proses sesi berakhir, exit={code}; menunggu penutupan sesi", flush=True)
                    ch.send({"t": "state", "state": state, "session_id": active, "exitcode": code})
                    completed = True
                try:
                    message = inbox.get(timeout=0.2)
                except queue.Empty:
                    continue
                kind = message.get("t")
                if kind == "start":
                    if active is not None:
                        raise ValueError("perintah start diterima sebelum sesi lama ditutup")
                    config = message["worker_config"]
                    if config["procs"] > procs or config["procs"] < 1:
                        ch.send({"t": "state", "state": "FAILED", "session_id": message["session_id"],
                                 "reason": "jumlah proses melebihi kapasitas"})
                        continue
                    active = message["session_id"]
                    completed = False
                    context = mp_context()
                    cancel = context.Event()
                    child = context.Process(target=execute_session,
                                       args=(message, (host, port), identity, hostname, cancel))
                    child.start()
                    print(f"[CONNECTED] sesi={active[:8]}, config={config}", flush=True)
                    ch.send({"t": "state", "state": "CONNECTED", "session_id": active})
                elif kind == "end" and message.get("session_id") == active:
                    stop_child(child, cancel)
                    child = None
                    active = None
                    ch.send({"t": "state", "state": "STANDBY", "session_id": None})
                    print("[STANDBY] sesi ditutup; konfigurasi simulasi direset", flush=True)
                elif kind == "shutdown":
                    shutdown.set()
                elif kind == "disconnected":
                    raise ConnectionError(message.get("error", "koneksi registry putus"))
        except (OSError, ValueError) as e:
            print(f"[DISCONNECTED] {e}; retry 3-5 detik", flush=True)
        finally:
            closed.set()
            if ch is not None:
                ch.close()
            if child is not None:
                stop_child(child, cancel)
            for thread in threads:
                thread.join(6)
                if thread.is_alive():
                    raise RuntimeError("thread supervisor belum berhenti; reconnect dibatalkan")
        if not shutdown.is_set():
            shutdown.wait(random.uniform(3, 5))
    print("[DISCONNECTED] supervisor berhenti bersih", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--managed", action="store_true")
    parser.add_argument("--master", help="IP_LAN:port")
    parser.add_argument("--procs", type=int, default=2, help="kapasitas proses per sesi")
    parser.add_argument("--name", default=socket.gethostname())
    a = parser.parse_args()
    if not a.master:
        a.master = input("IP LAN Master (atau IP:port): ").strip()
        if ":" not in a.master:
            a.master += ":9000"
    try:
        host, raw_port = a.master.rsplit(":", 1)
        port = int(raw_port)
        if not host or not 1 <= port <= 65535 or a.procs < 1:
            raise ValueError("alamat/kapasitas tidak valid")
    except ValueError as e:
        parser.error(str(e))
    if process_library() is None:
        print("[METRIK] psutil tidak tersedia; heartbeat tetap aktif, CPU/memori null", flush=True)
    try:
        supervise(host, port, a.name, a.procs)
    except KeyboardInterrupt:
        print("\n[DISCONNECTED] Ctrl+C; sesi dan subprocess sendiri sudah dibersihkan", flush=True)
