"""Artefak benchmark v3: validasi pembanding, ringkasan, dan grafik."""
import hashlib
import csv
import json
import statistics
from pathlib import Path

VERSION = "3.0"


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)


def summarize(root, rows, charts=True):
    """Hanya menulis folder benchmark baru milik coordinator, tidak mencari data lama."""
    root = Path(root)
    successful = [r for r in rows if r.get("success")]
    baselines = [r for r in successful if r["scenario"] == "sequential"]
    table = []
    for row in rows:
        valid = [r for r in baselines if r.get("workload") == row.get("workload")
                 and r.get("content_digest") == row.get("content_digest")]
        t = row.get("total_time_s")
        speedup = statistics.mean(r["total_time_s"] for r in valid) / t if valid and t and row.get("success") else None
        processes = row.get("total_processes", 1)
        table.append({"scenario": row["scenario"], "repeat": row["repeat"],
                      "workload_id": hashlib.sha256(json.dumps(row.get("workload"), sort_keys=True).encode()).hexdigest()[:8],
                      "pages_target": row.get("workload", {}).get("pages"),
                      "participants_id": ",".join(r["id"] for r in row.get("participants", [])),
                      "status": row["status"], "workers": row.get("workers", 0),
                      "processes": processes, "time_s": t,
                      "speedup": speedup, "efficiency_percent": speedup / processes * 100 if speedup is not None else None,
                      "throughput_pps": row.get("throughput_pps"),
                      "cpu_system_percent": row.get("cpu_avg_cluster"),
                      "memory_system_percent": row.get("mem_avg_cluster"),
                      "pages_ok": row.get("pages_ok"), "pages_failed": row.get("pages_failed"),
                      "reason": row.get("abort_reason"), "run_id": row["run_id"]})
    (root / "summary.json").write_text(json.dumps(table, indent=2), encoding="utf-8")
    if table:
        with (root / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    text = ["# Benchmark v3", "", "Sumber: " + str(root), "",
            "Data baru saja; bukan gabungan hasil historis. None berarti tidak tersedia/komparasi tidak sah.", "",
            "| Skenario | Ulangan | Status | Waktu (s) | Speedup | Efficiency (%) |", "|---|---|---|---|---|---|"]
    for r in table:
        text.append(f"| {r['scenario']} | {r['repeat']} | {r['status']} | {r['time_s']} | {r['speedup']} | {r['efficiency_percent']} |")
    text += ["", "Satu ulangan tidak mengukur variasi statistik. Grafik error bar memakai SD sampel bila n >= 2.",
             "Speedup hanya dihitung jika workload dan digest URL/konten cocok dengan baseline sukses.",
             "CPU/memori adalah penggunaan seluruh komputer; standby tidak dihitung pada distributed."]
    (root / "summary.md").write_text("\n".join(text), encoding="utf-8")
    if not charts or not table:
        return table
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    folder = root / "charts"
    folder.mkdir(exist_ok=True)

    def plot(name, key, title, selection=None):
        data = [r for r in table if r["status"] == "completed" and r.get(key) is not None
                and (selection is None or selection(r))]
        groups = {}
        for r in data:
            label = f"{r['scenario']} p={r['pages_target']}\n{r['workload_id']}/{r['processes']}proc/{hashlib.sha256(r['participants_id'].encode()).hexdigest()[:4]}"
            groups.setdefault(label, []).append(r[key])
        fig, ax = plt.subplots(figsize=(10, 4))
        labels = list(groups)
        if labels:
            means = [statistics.mean(groups[k]) for k in labels]
            deviations = [statistics.stdev(groups[k]) if len(groups[k]) > 1 else 0 for k in labels]
            ax.bar(labels, means, yerr=deviations, capsize=3)
            ax.tick_params(axis="x", labelrotation=35)
        else:
            ax.text(.5, .5, "Belum ada data valid", ha="center", transform=ax.transAxes)
        ax.set_title(title)
        ax.grid(axis="y", alpha=.2)
        fig.tight_layout()
        fig.savefig(folder / name, dpi=140)
        plt.close(fig)

    dist = lambda r: r["scenario"].startswith("dist_w")
    plot("execution_time.png", "time_s", "Execution time (detik), mean ± SD", dist)
    plot("speedup.png", "speedup", "Speedup vs jumlah Worker (label dist_wN)", dist)
    plot("efficiency.png", "efficiency_percent", "Efficiency per proses (%)", dist)
    plot("throughput.png", "throughput_pps", "Throughput (halaman/detik)", dist)
    plot("cpu.png", "cpu_system_percent", "CPU seluruh komputer (%)", dist)
    plot("memory.png", "memory_system_percent", "Memori seluruh komputer (%)", dist)
    plot("load_balancing.png", "time_s", "Static vs dynamic, mean ± SD (detik)", lambda r: r["scenario"].startswith("lb_"))
    fig, ax = plt.subplots(figsize=(7, 4))
    events = [(r["scenario"], e.get("recovery_s")) for r in rows for e in r.get("fault_events", []) if e.get("recovery_s") is not None]
    if events:
        ax.bar([f"{name}/{i+1}" for i,(name,_) in enumerate(events)], [v for _,v in events])
    else:
        ax.text(.5, .5, "Belum ada recovery terukur", ha="center", transform=ax.transAxes)
    ax.set_title("Recovery sejak deteksi (detik)")
    fig.tight_layout()
    fig.savefig(folder / "recovery.png", dpi=140)
    plt.close(fig)
    return table
