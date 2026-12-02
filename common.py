"""Modul bersama: protokol komunikasi Master-Worker (JSON per baris di atas TCP)."""
import json, os, socket, threading, time

ENC = "utf-8"

class Channel:
    """Pembungkus socket: kirim/terima pesan JSON satu baris, thread-safe untuk kirim."""
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.rfile = sock.makefile("r", encoding=ENC, newline="\n")
        self.lock = threading.Lock()

    def send(self, obj: dict):
        data = (json.dumps(obj, separators=(",", ":")) + "\n").encode(ENC)
        with self.lock:
            self.sock.sendall(data)

    def recv(self):
        line = self.rfile.readline()
        if not line:
            raise ConnectionError("koneksi ditutup")
        return json.loads(line)

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass
        # makefile memegang referensi socket; tutup juga pada pergantian sesi.
        try:
            self.rfile.close()
        except (OSError, ValueError):
            pass

def now():
    return time.monotonic()


def configure_listener(sock):
    """Windows memerlukan exclusive bind agar port tidak direbut listener kedua."""
    if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
