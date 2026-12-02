"""Worker pull-based dengan Pool per sesi; --persistent menunggu sesi Master berikutnya."""
import argparse, multiprocessing as mp, os, queue, random, signal, socket, threading, time, uuid
from common import Channel
from crawler_core import crawl_one
from worker_platform import system_metrics, process_library, mp_context


def _job(a):
    url, timeout, cpu_work, slow = a
    return crawl_one(url, timeout, cpu_work, slow)


def _sys():
    return system_metrics()


def _init_process(ready=None):
    # Ctrl+C ditangani parent agar proses anak tidak meninggalkan traceback/resource.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    if ready is not None:
        ready.put(os.getpid())


def _session(a, host, port, instance_id, state, cancel=None, registration=None):
    """Satu koneksi saja. Semua resource harus bersih sebelum fungsi kembali."""
    sock = None
    ch = None
    pool = None
    heartbeat = None
    receiver = None
    stop_hb = threading.Event()
    disconnected = threading.Event()
    done_tasks = 0
    try:
        sock = socket.create_connection((host, port), timeout=5)
        ch = Channel(sock)
        # Timeout handshake boleh dipakai karena koneksi ditutup jika handshake gagal.
        hello = {"t": "register", "name": a.name, "cores": a.procs,
                 "instance_id": instance_id, "previous_session": state["last_session"]}
        hello.update(registration or {})
        ch.send(hello)
        reply = ch.recv()
        if reply.get("t") == "standby":
            return False, reply.get("reason", "slot belum tersedia")
        if reply.get("t") != "ok":
            raise ConnectionError(reply.get("error", "respons registrasi tidak valid"))
        if a.persistent and not reply.get("session_id"):
            raise SystemExit("Persistent mode memerlukan master.py versi sesi; perbarui Master terlebih dahulu")
        sock.settimeout(None)
        state["last_session"] = reply.get("session_id")
        state["accepted"] = True
        me = reply["name"]
        print(f"[CONNECTED] {me}, sesi={state['last_session']}, procs={a.procs}", flush=True)

        def hb():
            try:
                _sys()  # Sampel pertama menginisialisasi interval CPU psutil.
            except Exception as e:
                print(f"[METRIK] inisialisasi sensor gagal: {e}", flush=True)
            warned = False
            while not stop_hb.wait(a.hb_interval):
                try:
                    c, m = _sys()
                except Exception as e:
                    c, m = None, None
                    if not warned:
                        print(f"[METRIK] sensor gagal: {e}; heartbeat tetap dikirim", flush=True)
                        warned = True
                try:
                    ch.send({"t": "hb", "cpu": c, "mem": m})
                except (ConnectionError, OSError) as e:
                    if not stop_hb.is_set():
                        print(f"[HEARTBEAT] gagal mengirim ke {host}:{port}: {e}", flush=True)
                    disconnected.set()
                    ch.close()
                    return

        inbox = queue.Queue()

        def receive():
            # Parent tidak memblokir pada readline, sehingga Ctrl+C tetap responsif.
            while not stop_hb.is_set():
                try:
                    inbox.put((ch.recv(), None))
                except (ConnectionError, OSError, ValueError) as e:
                    disconnected.set()
                    inbox.put((None, e))
                    return

        heartbeat = threading.Thread(target=hb, daemon=True)
        receiver = threading.Thread(target=receive, daemon=True)
        heartbeat.start()
        receiver.start()
        context = mp_context()
        ready = context.Queue()
        pool = context.Pool(a.procs, initializer=_init_process, initargs=(ready,))
        for _ in range(a.procs):
            ready.get(timeout=30)
        ready.close()
        ready.join_thread()
        while True:
            if cancel is not None and cancel.is_set():
                raise InterruptedError("sesi dihentikan supervisor")
            ch.send({"t": "request", "session_id": state["last_session"]})
            while True:
                try:
                    m, error = inbox.get(timeout=0.5)
                    if error is not None:
                        raise error
                    break
                except queue.Empty:
                    if cancel is not None and cancel.is_set():
                        raise InterruptedError("sesi dihentikan supervisor")
                    continue
            if m["t"] == "stop":
                status = m.get("status")
                if status in ("completed", "completed_with_errors"):
                    print(f"[COMPLETED] {me}: {status}; {done_tasks} task. "
                          "Keberhasilan eksperimen mengikuti laporan Master.", flush=True)
                elif status is None:
                    print(f"[COMPLETED] {me}: menerima stop dari Master lama; "
                          f"{done_tasks} task, status keberhasilan tidak tersedia.", flush=True)
                else:
                    print(f"[SESSION] {me}: {status}; {m.get('reason', '')}; "
                          f"{done_tasks} task. Bukan penyelesaian sukses.", flush=True)
                return True, "menunggu sesi Master berikutnya"
            if m["t"] == "wait":
                time.sleep(0.2)
                continue
            if m["t"] != "task":
                raise ValueError(f"pesan Master tidak dikenal: {m.get('t')}")
            print(f"[PROCESSING] {me}: task={m['id']}, URL={len(m['items'])}", flush=True)
            if (a.crash_after_tasks or getattr(a, "fault_kind", None) == "crash") and done_tasks >= a.crash_after_tasks:
                print(f"[FAULT] {me}: SIMULASI CRASH; proses keluar, tidak reconnect", flush=True)
                ch.send({"t": "fault", "kind": "crash", "worker_wall_time": time.time(),
                         "session_id": state["last_session"]})
                pool.terminate()
                pool.join()
                os._exit(137)
            if (a.hang_after_tasks or getattr(a, "fault_kind", None) == "hang") and done_tasks >= a.hang_after_tasks:
                ending = "menunggu penutupan sesi dari supervisor" if cancel is not None else "menunggu operator menghentikan program"
                print(f"[FAULT] {me}: SIMULASI HANG; heartbeat berhenti, {ending}", flush=True)
                ch.send({"t": "fault", "kind": "hang", "worker_wall_time": time.time(),
                         "session_id": state["last_session"]})
                stop_hb.set()
                # Sengaja tidak bereaksi pada disconnect: jangan membatalkan skenario hang.
                while cancel is None or not cancel.wait(0.2):
                    if cancel is None:
                        time.sleep(0.5)
                raise InterruptedError("simulasi hang diakhiri setelah sesi oleh supervisor")
            t0 = time.perf_counter()
            pending = pool.map_async(_job, [(u, a.timeout, a.cpu_work, a.slowdown)
                                            for u in m["items"]], chunksize=1)
            # Poll hanya agar Ctrl+C/disconnect dapat membersihkan Pool di Windows.
            while True:
                if cancel is not None and cancel.is_set():
                    raise InterruptedError("sesi dihentikan supervisor")
                if disconnected.is_set():
                    raise ConnectionError("koneksi heartbeat putus saat pemrosesan task")
                try:
                    res = pending.get(timeout=0.5)
                    break
                except mp.TimeoutError:
                    continue
            ch.send({"t": "result", "id": m["id"],
                     "elapsed": round(time.perf_counter() - t0, 4), "results": res,
                     "session_id": state["last_session"]})
            done_tasks += 1
            print(f"[CONNECTED] {me}: hasil task terkirim; menunggu pekerjaan", flush=True)
    finally:
        # Tidak ada heartbeat, socket, atau Pool sesi lama yang dipakai ulang.
        stop_hb.set()
        if ch is not None:
            ch.close()
        elif sock is not None:
            sock.close()
        if pool is not None:
            pool.terminate()
            pool.join()
        for thread in (heartbeat, receiver):
            if thread is not None:
                thread.join(timeout=10)
                if thread.is_alive():
                    raise RuntimeError("thread sesi belum berhenti; reconnect dibatalkan")


def main():
    import sys
    if len(sys.argv) == 1 or "--managed" in sys.argv:
        from worker_supervisor import main as supervisor_main
        supervisor_main()
        return
    p = argparse.ArgumentParser()
    p.add_argument("--master", required=True, help="host:port")
    p.add_argument("--name", default=socket.gethostname())
    p.add_argument("--procs", type=int, default=os.cpu_count() or 1)
    p.add_argument("--timeout", type=float, default=10)
    p.add_argument("--cpu-work", type=int, default=1)
    p.add_argument("--slowdown", type=float, default=1.0)
    p.add_argument("--hb-interval", type=float, default=1.0)
    p.add_argument("--crash-after-tasks", type=int, default=0, help="simulasi: proses mati mendadak saat memegang task ke-N+1")
    p.add_argument("--hang-after-tasks", type=int, default=0, help="simulasi: berhenti heartbeat & macet")
    p.add_argument("--persistent", action="store_true",
                   help="tetap standby untuk sesi Master berikutnya sampai Ctrl+C")
    a = p.parse_args()
    if a.procs < 1 or a.timeout <= 0 or a.hb_interval <= 0:
        p.error("procs, timeout, dan hb-interval harus positif")
    try:
        host, port = a.master.rsplit(":", 1)
        port = int(port)
        if not host or not 1 <= port <= 65535:
            raise ValueError("host/port tidak valid")
    except ValueError:
        p.error("--master harus berupa IP_LAN:port, contoh 192.168.1.10:9000")
    if process_library() is None:
        print("[METRIK] psutil belum terpasang; CPU/memori tidak tersedia. "
              "Pasang dengan python -m pip install -r requirements.txt.", flush=True)
    instance_id = uuid.uuid4().hex
    state = {"last_session": None, "accepted": False}
    attempts = 0
    last_notice = None
    notice_time = 0
    if a.persistent:
        print(f"[STANDBY] menunggu Master {host}:{port}; Ctrl+C untuk keluar", flush=True)
    try:
        while True:
            attempts += 1
            try:
                accepted, reason = _session(a, host, port, instance_id, state)
                if not a.persistent:
                    if not accepted:
                        raise SystemExit(f"Master belum menerima Worker: {reason}")
                    return
            except (ConnectionError, OSError, ValueError, KeyError) as e:
                reason = f"{host}:{port}: {type(e).__name__}: {e}"
                if not a.persistent and state["accepted"]:
                    print(f"[KONEKSI] sesi terputus: {reason}", flush=True)
                    return
                if not a.persistent and attempts >= 60:
                    raise SystemExit(f"tidak bisa terhubung ke Master: {reason}")
            if reason != last_notice or time.monotonic() - notice_time >= 30:
                print(f"[STANDBY] {reason}; "
                      f"{'retry otomatis 3-5 detik' if a.persistent else 'mencoba koneksi kembali'}", flush=True)
                last_notice, notice_time = reason, time.monotonic()
            time.sleep(random.uniform(3, 5) if a.persistent else 1)
    except KeyboardInterrupt:
        print("\n[STOPPED] Ctrl+C: resource Worker sudah dibersihkan", flush=True)


if __name__ == "__main__":
    main()
