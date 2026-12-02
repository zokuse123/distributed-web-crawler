# Benchmark v3

Sumber: results\benchmark_20261125_155240_4e3047

Data baru saja; bukan gabungan hasil historis. None berarti tidak tersedia/komparasi tidak sah.

| Skenario | Ulangan | Status | Waktu (s) | Speedup | Efficiency (%) |
|---|---|---|---|---|---|
| sequential | 1 | completed | 18.786 | 1.0031140210795273 | 100.31140210795273 |
| lp_p2 | 1 | completed | 9.937 | 1.8963973030089565 | 94.81986515044782 |
| dist_w9 | 1 | completed | 3.283 | 5.740024367956138 | 31.88902426642299 |
| dist_w1 | 1 | completed | 13.754 | 1.3701105133052203 | 68.50552566526102 |
| dist_w2 | 1 | completed | 6.431 | 2.9302596796765665 | 73.25649199191416 |
| dist_w4 | 1 | completed | 3.687 | 5.11106590724166 | 63.888323840520755 |
| dist_w6 | 1 | completed | 2.832 | 6.654131355932204 | 55.451094632768374 |
| dist_w9 | 1 | completed | 2.487 | 7.577201447527141 | 42.09556359737301 |
| lb_static | 1 | completed | 7.683 | 2.45275283092542 | 13.626404616252334 |
| lb_dynamic | 1 | completed | 3.651 | 5.161462612982745 | 28.674792294348585 |
| fault_crash | 1 | completed | 2.852 | 6.607468443197757 | 36.708158017765314 |
| fault_hang | 1 | completed | 7.634 | 2.468496201205135 | 13.713867784472972 |
| sequential | 1 | completed | 18.903 | 0.9969052531344231 | 99.69052531344231 |
| lp_p2 | 1 | completed | 9.734 | 1.9359461680706802 | 96.797308403534 |
| dist_w1 | 1 | completed | 14.033 | 1.3428703769685741 | 67.14351884842871 |
| dist_w2 | 1 | completed | 9.09 | 2.073102310231023 | 51.82755775577558 |
| dist_w4 | 1 | completed | 6.14 | 3.0691368078175896 | 38.36421009771987 |
| dist_w6 | 1 | completed | 4.243 | 4.441315107235447 | 37.01095922696205 |
| dist_w9 | 1 | completed | 3.137 | 6.007172457762193 | 33.37318032090108 |
| lb_static | 1 | completed | 8.43 | 2.2354092526690392 | 12.418940292605773 |
| lb_dynamic | 1 | completed | 3.602 | 5.2316768461965575 | 29.064871367758656 |
| fault_crash | 1 | completed | 3.394 | 5.552298173246906 | 30.846100962482815 |
| fault_hang | 1 | completed | 10.129 | 1.8604501925165369 | 10.335834402869649 |

Satu ulangan tidak mengukur variasi statistik. Grafik error bar memakai SD sampel bila n >= 2.
Speedup hanya dihitung jika workload dan digest URL/konten cocok dengan baseline sukses.
CPU/memori adalah penggunaan seluruh komputer; standby tidak dihitung pada distributed.