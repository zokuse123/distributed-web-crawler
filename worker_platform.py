"""Adaptasi Worker: sensor opsional dan context multiprocessing tanpa mengubah protokol."""
import multiprocessing as mp
import os
import signal
import sys
import threading

_library = None
_loaded = False
_warned = set()
_local = threading.local()


def warn_once(key, error):
    if key not in _warned:
        _warned.add(key)
        print(f"[UNAVAILABLE] {key}: {type(error).__name__}: {error}", flush=True)


def process_library():
    global _library, _loaded
    if not _loaded:
        _loaded = True
        try:
            import psutil
            _library = psutil
        except Exception as e:
            # Android dapat menolak /proc bahkan saat import, bukan hanya saat sampling.
            warn_once("psutil import", e)
    return _library


def system_metrics():
    library = process_library()
    if library is None:
        return None, None
    cpu = memory = None
    try:
        value = library.cpu_percent(None)
        if getattr(_local, "cpu_primed", False):
            cpu = value
        _local.cpu_primed = True  # Sampel pertama psutil bukan interval CPU yang sah.
    except Exception as e:
        warn_once("CPU sistem", e)
    try:
        memory = library.virtual_memory().percent
    except Exception as e:
        warn_once("memori sistem", e)
    return cpu, memory


def is_android():
    return (sys.platform == "android" or hasattr(sys, "getandroidapilevel")
            or bool(os.environ.get("ANDROID_ROOT") and os.environ.get("PREFIX", "").startswith("/data/")))


def mp_context():
    # fork dari supervisor multithread berisiko mewarisi lock/socket di Android.
    return mp.get_context("spawn") if is_android() else mp.get_context()


def isolate_session():
    if is_android() and hasattr(os, "setsid"):
        try:
            os.setsid()
        except OSError as e:
            warn_once("isolasi process group", e)


def terminate_session_group(pid):
    """Hanya group sesi milik child yang terisolasi; tidak pernah group supervisor."""
    if not is_android() or not hasattr(os, "killpg"):
        return False
    try:
        if os.getpgid(pid) != pid or os.getsid(pid) != pid:
            return False
        os.killpg(pid, signal.SIGTERM)
        return True
    except ProcessLookupError:
        return True
    except OSError as e:
        warn_once("cleanup process group", e)
        return False
