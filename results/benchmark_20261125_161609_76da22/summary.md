# Benchmark v3

Sumber: results\benchmark_20261125_161609_76da22

Data baru saja; bukan gabungan hasil historis. None berarti tidak tersedia/komparasi tidak sah.

| Skenario | Ulangan | Status | Waktu (s) | Speedup | Efficiency (%) |
|---|---|---|---|---|---|
| sequential | 1 | completed | 18.662 | 1.0 | 100.0 |
| lp_p2 | 1 | completed | 9.757 | 1.9126780772778518 | 95.63390386389258 |
| dist_w9 | 1 | completed | 2.951 | 6.323957980345645 | 35.13309989080914 |
| dist_w1 | 1 | completed | 12.229 | 1.526044647967945 | 76.30223239839725 |
| dist_w2 | 1 | completed | 6.64 | 2.810542168674699 | 70.26355421686748 |
| dist_w4 | 1 | completed | 3.52 | 5.3017045454545455 | 66.27130681818181 |
| dist_w6 | 1 | completed | 2.712 | 6.8812684365781704 | 57.34390363815142 |
| dist_w9 | 1 | completed | 2.449 | 7.620253164556962 | 42.33473980309424 |
| lb_static | 1 | completed | 7.189 | 2.5959104186952286 | 14.421724548306825 |
| lb_dynamic | 1 | completed | 2.848 | 6.552668539325842 | 36.40371410736579 |
| fault_crash | 1 | completed | 2.84 | 6.57112676056338 | 36.50625978090767 |
| fault_hang | 1 | completed | 7.938 | 2.3509700176366843 | 13.060944542426023 |

Satu ulangan tidak mengukur variasi statistik. Grafik error bar memakai SD sampel bila n >= 2.
Speedup hanya dihitung jika workload dan digest URL/konten cocok dengan baseline sukses.
CPU/memori adalah penggunaan seluruh komputer; standby tidak dihitung pada distributed.