"""Situs uji lokal (dibangkitkan deterministik) agar eksperimen terkontrol & etis.
Graf halaman: /page/<i>, i=0..N-1, setiap halaman berisi tautan ke halaman lain + teks acak deterministik."""
import argparse, os, random, socket, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WORDS = ("paralel sistem terdistribusi master worker komputasi jaringan tugas beban seimbang "
         "toleransi kegagalan kinerja percepatan efisiensi proses inti memori data halaman "
         "crawler tautan indeks antrean heartbeat pemulihan").split()

class TestHTTPServer(ThreadingHTTPServer):
    # Backlog harus ditetapkan sebelum konstruktor memanggil listen().
    request_queue_size = 512
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class H(BaseHTTPRequestHandler):
    N, DELAY, WORDS_N = 2000, 0.05, 1500
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path
        if p in ("/", "/index.html"):
            i = 0
        elif p.startswith("/page/"):
            try: i = int(p.split("/")[2])
            except Exception: i = -1
        else:
            i = -1
        if not (0 <= i < self.N):
            self.send_response(404)
            self.end_headers()
            return
        time.sleep(self.DELAY)  # latensi jaringan/server tersimulasi
        rnd = random.Random(i)
        N = self.N
        tgt = {(i + 1) % N, (2 * i + 1) % N, (2 * i + 2) % N, (7 * i + 3) % N, rnd.randrange(N)}
        links = "".join(f'<li><a href="/page/{t}">halaman {t}</a></li>' for t in sorted(tgt))
        text = " ".join(rnd.choice(WORDS) for _ in range(self.WORDS_N))
        body = f"<html><head><title>Halaman {i}</title></head><body><h1>Halaman {i}</h1><p>{text}</p><ul>{links}</ul></body></html>".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--pages", type=int, default=2000)
    ap.add_argument("--delay", type=float, default=0.05)
    ap.add_argument("--words", type=int, default=1500)
    a = ap.parse_args()
    H.N, H.DELAY, H.WORDS_N = a.pages, a.delay, a.words
    srv = TestHTTPServer((a.host, a.port), H)
    print(f"Test site: {a.pages} halaman, delay {a.delay}s di {a.host}:{a.port}", flush=True)
    srv.serve_forever()
