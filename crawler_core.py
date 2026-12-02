"""Inti crawler: fetch halaman, ekstraksi link, dan analisis teks (CPU-bound ringan).
Hanya memakai pustaka standar Python agar mudah dipasang di 10 node."""
import hashlib, re, time, urllib.request, urllib.error
from collections import Counter
from html.parser import HTMLParser
from urllib.parse import urljoin, urldefrag, urlparse

UA = "UAS-KPST-Crawler/1.0 (tugas kuliah; hanya situs yang diizinkan)"
WORD_RE = re.compile(r"[a-zA-Z]{3,}")

class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.title, self._in_title, self.text = [], "", False, []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v:
                    self.links.append(v)
        elif tag == "title":
            self._in_title = True
    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
    def handle_data(self, data):
        if self._in_title:
            self.title += data
        else:
            self.text.append(data)

def analyze_text(text: str, cpu_work: int = 1):
    """Tokenisasi + frekuensi kata + hash. cpu_work mengulang analisis untuk menaikkan beban CPU."""
    for _ in range(max(1, cpu_work)):
        words = [w.lower() for w in WORD_RE.findall(text)]
        freq = Counter(words)
        digest = hashlib.sha256(text.encode("utf-8", "ignore")).hexdigest()
    return len(words), freq.most_common(5), digest[:12]

def crawl_one(url: str, timeout: float = 10.0, cpu_work: int = 1, slowdown: float = 1.0):
    """Mengembalikan dict hasil untuk satu URL. Tidak pernah melempar exception."""
    t0 = time.perf_counter()
    res = {"url": url, "ok": False, "status": 0, "links": [], "title": "", "words": 0,
           "top": [], "sha": "", "bytes": 0, "err": ""}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype = r.headers.get("Content-Type", "")
            raw = r.read(2_000_000)
            res["status"] = r.status
        res["bytes"] = len(raw)
        if "html" in ctype or not ctype:
            html = raw.decode("utf-8", "ignore")
            p = _LinkParser()
            p.feed(html)
            res["title"] = p.title.strip()[:120]
            seen, out = set(), []
            for h in p.links:
                absu, _ = urldefrag(urljoin(url, h))
                if urlparse(absu).scheme in ("http", "https") and absu not in seen:
                    seen.add(absu)
                    out.append(absu)
            res["links"] = out
            res["words"], res["top"], res["sha"] = analyze_text(" ".join(p.text), cpu_work)
        res["ok"] = True
    except urllib.error.HTTPError as e:
        res["status"] = e.code
        res["err"] = f"HTTPError: {e.code}"
    except Exception as e:  # noqa
        res["err"] = f"{type(e).__name__}: {e}"[:200]
    el = time.perf_counter() - t0
    if slowdown > 1.0:  # emulasi node lemah (heterogenitas)
        time.sleep((slowdown - 1.0) * el)
    res["fetch_s"] = round(time.perf_counter() - t0, 4)
    return res

def allowed(url: str, domains):
    if not domains:
        return True
    h = urlparse(url).hostname or ""
    return any(h == d or h.endswith("." + d) for d in domains)
