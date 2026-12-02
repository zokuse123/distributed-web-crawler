"""Analisis hasil: membaca results/*.json -> tabel (Markdown/CSV) + grafik PNG di folder report_assets/.
Metrik: Execution Time, Speedup (T_seq/T_n), Efficiency (Speedup/n), Throughput, CPU/Mem, Imbalance, Recovery Time."""
import csv, glob, json, os, re, statistics as st, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = sys.argv[1] if len(sys.argv) > 1 else "results"
OUT = sys.argv[2] if len(sys.argv) > 2 else "report_assets"

if os.path.isdir(OUT) and os.listdir(OUT):
    raise SystemExit("Direktori laporan sudah berisi file; pilih direktori output baru")
os.makedirs(OUT, exist_ok=True)

def load(pat):
    data = []
    for f in sorted(glob.glob(f"{R}/{pat}")):
        if f.endswith(".pages.jsonl"):
            continue
        with open(f, encoding="utf-8") as stream:
            row = json.load(stream)
        # Hasil abort/error tidak boleh masuk grafik percepatan sebagai run sukses.
        if row.get("success") is False or row.get("pages_failed", 0) or row.get("pages_pending", 0):
            print(f"[LEWATI] {f}: eksperimen gagal/tidak lengkap")
            continue
        data.append(row)
    return data
def mean(xs):
    xs = [x for x in xs if x is not None]
    return st.mean(xs) if xs else float("nan")
def sd(xs): return st.stdev(xs) if len(xs) > 1 else 0.0
md = []
def table(title, head, rows):
    md.append(f"\n### {title}\n\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for r in rows: md.append("| " + " | ".join(str(x) for x in r) + " |")
    filename = re.sub(r"\W+", "_", title.lower())
    with open(f"{OUT}/{filename}.csv", "x", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)

seq = load("seq_r*.json")
T1 = mean([x["total_time_s"] for x in seq])

def check_workload(data):
    # Jumlah halaman hanya pemeriksaan awal; kesamaan URL/hash dicek dari JSONL.
    counts = {x["pages_ok"] for x in seq + data}
    if seq and len(counts) != 1:
        raise SystemExit("Jumlah halaman baseline dan run berbeda; speedup tidak sah")

check_workload([])
if seq:
    table("Sequential baseline", ["Ulangan", "Waktu (s)", "Halaman", "Throughput (hal/s)"],
          [[i + 1, x["total_time_s"], x["pages_ok"], x["throughput_pps"]] for i, x in enumerate(seq)]
          + [["Rata-rata", round(T1, 2), seq[0]["pages_ok"], round(mean([x["throughput_pps"] for x in seq]), 2)]])
# Local parallel
rows, xs, ys = [], [], []
for p in (1, 2, 4, 8):
    d = load(f"lp_p{p}_r*.json")
    if not d: continue
    check_workload(d)
    t = mean([x["total_time_s"] for x in d])
    s = T1 / t if seq else float("nan")
    rows.append([p, round(t, 2), round(sd([x["total_time_s"] for x in d]), 2), round(s, 2), round(s / p, 2),
                 round(mean([x["throughput_pps"] for x in d]), 2)])
    xs.append(p)
    ys.append(s)
if rows:
    table("Local parallel", ["Proses", "Waktu (s)", "SD", "Speedup", "Efficiency", "Throughput (hal/s)"], rows)
# Distributed / scalability
rows, ns, ts, sp, ef, th, process_counts = [], [], [], [], [], [], []
for n in (1, 2, 4, 6, 9):
    d = load(f"dist_w{n}_r*.json")
    if not d: continue
    check_workload(d)
    t = mean([x["total_time_s"] for x in d])
    s = T1 / t if seq else float("nan")
    tp = mean([sum(w["cores"] for w in x["per_worker"]) for x in d])  # total proses paralel di seluruh worker
    rows.append([n, int(tp), round(t, 2), round(sd([x["total_time_s"] for x in d]), 2), round(s, 2), round(s / tp, 2),
                 round(mean([x["throughput_pps"] for x in d]), 2), round(mean([x["cpu_avg_cluster"] for x in d]), 1),
                 round(mean([x["mem_avg_cluster"] for x in d]), 1)])
    process_counts.append(tp)
    ns.append(n)
    ts.append(t)
    sp.append(s)
    ef.append(s / tp)
    th.append(mean([x["throughput_pps"] for x in d]))
if rows:
    table("Scalability (distributed)", ["Worker", "Total proses", "Waktu (s)", "SD", "Speedup", "Efficiency (S/proses)", "Throughput (hal/s)", "CPU rata2 (%)", "Mem rata2 (%)"], rows)
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
    ax[0].plot(ns, ts, "o-")
    ax[0].set(title="Waktu eksekusi", xlabel="Jumlah worker", ylabel="detik")
    ax[1].plot(ns, sp, "o-", label="Speedup")
    ax[1].plot(ns, process_counts, "k--", label="Ideal (total proses)")
    ax[1].legend()
    ax[1].set(title="Speedup", xlabel="Jumlah worker")
    ax[2].plot(ns, ef, "o-", color="g")
    ax[2].set(title="Efficiency", xlabel="Jumlah worker", ylim=(0, 1.1))
    for a in ax: a.grid(alpha=.3)
    plt.tight_layout()
    plt.savefig(f"{OUT}/scalability.png", dpi=150)
    plt.close()
    plt.figure(figsize=(5, 3.5))
    plt.bar([str(n) for n in ns], th)
    plt.title("Throughput")
    plt.xlabel("Jumlah worker")
    plt.ylabel("halaman/detik")
    plt.tight_layout()
    plt.savefig(f"{OUT}/throughput.png", dpi=150)
    plt.close()
# Load balancing
rows = []
names = {"static": "Tanpa LB (static)", "dynamic": "Dynamic LB"}
for m in ("static", "dynamic"):
    d = load(f"lb_{m}_r*.json")
    if d: rows.append([names[m], round(mean([x["total_time_s"] for x in d]), 2), round(mean([x["throughput_pps"] for x in d]), 2),
                       round(mean([x["imbalance_max_over_mean"] for x in d]), 2), round(mean([x["cv_urls"] for x in d]), 3),
                       round(mean([x["busy_max_over_mean"] for x in d]), 2)])
if rows:
    table("Load balancing", ["Mode", "Waktu (s)", "Throughput", "Max/Mean URL", "CV URL", "Max/Mean busy"], rows)
    d = load("lb_static_r1.json") + load("lb_dynamic_r1.json")
    if len(d) == 2:
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
        for a, x, t in zip(ax, d, ("Tanpa LB (static)", "Dynamic LB")):
            a.bar(range(1, len(x["per_worker"]) + 1), [w["urls"] for w in x["per_worker"]])
            a.set(title=t, xlabel="Worker")
        ax[0].set_ylabel("URL diproses")
        plt.tight_layout()
        plt.savefig(f"{OUT}/load_balancing.png", dpi=150)
        plt.close()
# Fault tolerance
rows = []
for kind in ("crash", "hang"):
    for i, x in enumerate(load(f"fault_{kind}_r*.json"), 1):
        for e in x["fault_events"]:
            rows.append([kind, i, e["reason"], e["detect_delay_s"], e["requeued_urls"], e["recovery_s"], x["pages_ok"], x["pages_failed"], x["total_time_s"]])
if rows:
    table("Fault tolerance", ["Skenario", "Ulangan", "Deteksi oleh", "Delay deteksi (s)", "URL di-requeue", "Recovery time (s)", "Halaman OK", "Gagal", "Total (s)"], rows)
with open(f"{OUT}/hasil_ringkas.md", "x", encoding="utf-8") as f:
    f.write("\n".join(md))
print("\n".join(md))
