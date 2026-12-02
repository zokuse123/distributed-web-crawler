> Catatan historis sebelum cleanup struktur. Untuk lokasi file terkini lihat [CLEANUP_AUDIT.md](CLEANUP_AUDIT.md); perintah operasi terbaru ada di [README utama](../README.md).

# Finalisasi source v3

## Alur kerja

Master tanpa argumen memilih IPv4, menjalankan situs deterministik dan listener,
kemudian melayani registry di thread terpisah dari menu. Menu memilih N peserta
standby secara deterministik. Master membuat scheduler baru dan mengirim
start(session_id, slot, konfigurasi) melalui koneksi control.

Supervisor Worker membuat proses sesi baru. Proses sesi membuka koneksi TCP
session, menyiapkan Pool2, heartbeat dan receiver, lalu menarik batch. Scheduler
menunggu seluruh peserta dan Pool siap, baru memulai timer dan dispatch. Hasil
mengandung ID sesi; hasil/koneksi lama ditolak. Master mengumpulkan frontier,
hasil, metrik, dan fault. Worker cadangan tidak masuk metrik.

Setelah selesai/abort, Master mengirim end pada supervisor. Child yang sehat,
crash atau hang dibersihkan; supervisor mengirim STANDBY. Master menyimpan JSON,
JSONL, dan ringkasan lalu kembali ke menu. Menu9/akhir rangkaian menghasilkan PNG.
Menu0 menutup hanya server/koneksi milik program. Ctrl+C Worker membersihkan
subprocess sesi miliknya lalu keluar.

## Struktur akhir (artefak lama tetap ada)

```text
dwc/
  master.py                 # entry point + scheduler
  console_master.py         # registry/menu/orchestrator
  worker.py                 # entry point + eksekusi sesi
  worker_supervisor.py       # supervisor persisten
  common.py, crawler_core.py, testsite.py
  sequential.py, benchmark_report.py, analyze.py
  requirements.txt, requirements-analysis.txt
  README.md, WORKER_WINDOWS.md, PENGUJIAN_WINDOWS.md
  RUNBOOK_DEMO.md, VALIDASI_FINAL.md, FINALISASI.md
  validate_runtime.py, validate_interrupt_worker.py
  rollback/source_before_final_20261124_151735_757e4c.zip
  packages/worker_final_v3_20261124.zip
  results/benchmark_TIMESTAMP_ID/
  validation/local_TIMESTAMP_ID/
  validation/benchmark_modes_fccc10ca/
  validation/package_be4dd1af/
  tests/check_benchmark_modes.py
  ...source/script, hasil, log, grafik dan ZIP lama...
```

## File yang diubah

| File | Perubahan |
|---|---|
| master.py | Entry interaktif; gate Pool siap; session routing; validasi stale; task pertama terkontrol khusus fault; event recovery; sample count; exclusive bind Windows |
| worker.py | Dispatch supervisor noargs/managed; sesi cancellable; fault_kind terkontrol; readiness Pool; monotonik; ID pada pesan |
| common.py | Clock monotonik; cleanup reader/socket; helper exclusive listener Windows |
| crawler_core.py | Durasi fetch memakai perf_counter; algoritma fetch/parsing tetap |
| sequential.py | Readiness Pool, setup terpisah, sampler sistem, digest, cleanup interrupt dan return hasil programatik |
| testsite.py | Exclusive bind Windows, default situs deterministik tetap modular |
| requirements.txt | Dependensi Master psutil/matplotlib dengan batas versi minimum |
| requirements-analysis.txt | Alias instalasi requirements utama |
| README.md | Panduan lengkap v3 dalam bahasa Indonesia |
| WORKER_WINDOWS.md | Panduan paket Worker singkat dan dependency closure |
| PENGUJIAN_WINDOWS.md | Prosedur baru melalui satu menu |

File baru: console_master.py, worker_supervisor.py, benchmark_report.py,
validate_runtime.py, validate_interrupt_worker.py, RUNBOOK_DEMO.md,
VALIDASI_FINAL.md, FINALISASI.md, harness tests/check_benchmark_modes.py,
backup/manifest, ZIP final, serta hasil/log validasi terpisah.

## Checklist UAS dan batas pembuktian

| Persyaratan | Implementasi dan validasi |
|---|---|
| Master–Worker dan task decomposition | Frontier di Master; batch URL; satu URL/job Pool; runtime lokal lolos |
| Multicore/multiprocessing | Pool2 per Worker; readiness dan cleanup diuji; belum profiling core fisik tiap laptop |
| TCP antarkomputer | Control/session TCP; runtime localhost lolos; LAN fisik final masih menunggu |
| Dynamic load balancing | Shared queue + EWMA + guided batch; runtime lolos |
| Static comparison | Hash partition + shared requeue; peserta/workload sama; slowdown4 dari Master diuji |
| Heartbeat, deteksi, retry/requeue, recovery | Crash/hang nyata pada proses sesi, tidak disamarkan registryHB; runtime lokal lolos |
| Sequential/local parallel/distributed | Semua tersedia dari menu dan diuji |
| Scalability1/2/4/6/9 | Diuji berurutan pada 9 supervisor lokal yang sama |
| Dukungan1 Master+9 Worker | Sembilan koneksi/peserta aktif terbukti lokal; 10 perangkat fisik belum diverifikasi |
| Semua11 skenario / Full3x | Quick11 dan Full33 pada workload kecil lolos; subset dilewati secara eksplisit |
| Time/speedup/efficiency/throughput | Disimpan, clock monotonik, workload/digest pembanding diperiksa |
| CPU/mem utilization | Metrik sistem psutil; null jika tidak ada sampel; bukan metrik khusus crawler |
| Recovery time | Dari deteksi sampai URL terdampak berhasil; event dan status tersimpan |
| Report/video | Ringkasan, delapan grafik dan runbook <=5menit tersedia; kesimpulan fisik wajib memakai data fisik |
| Backup/data lama | Backup source tersedia; SHA256110 artefak lama tidak berubah |

## Contoh terminal aktual

Kutipan dari validasi paket (localhost, bukan LAN fisik):

```text
No Hostname             IP              Proc Status        Task Hal.OK CPU%  Mem%  HB(s)
 1 ZogungKusuSeju       127.0.0.1          2 STANDBY          0      0 N/A   N/A   N/A
[RUN] dist_w1 ...
[SELESAI] 20 halaman, gagal 0, 0.111s, 180.048 halaman/s, imbalance=1.0
```

N/A pada contoh benar-benar belum tersedia karena registry baru tersambung,
bukan angka CPU/memory dummy. Hostname dan IP fisik praktikum akan berbeda.
Menu1 setelah run menampilkan task/halaman sesi terakhir; counter direset saat
peserta dipilih pada sesi berikutnya.

## Bug yang ditemukan dan diperbaiki

Fault tidak terpicu pada workload singkat diselesaikan dengan fault_kind dan
prioritas dispatch pertama khusus skenario fault. Double bind Windows ditemukan
melalui pengujian konflik port, lalu diperbaiki dengan SO_EXCLUSIVEADDRUSE pada
TCP dan HTTP. Percobaan gagal tetap ada; lihat VALIDASI_FINAL.md.

## Keterbatasan tersisa

- LAN/Wi-Fi 10 laptop dan Ctrl+C fisik berbagai terminal belum diuji di sini.
- Tidak ada checkpoint/resume Master, TLS/auth, batas ukuran pesan, atau robots
  dan rate limit situs publik. Gunakan jaringan praktikum dan situs simulasi.
- Lease dapat menyebabkan kerja duplikat; Pool macet belum otomatis diganti.
- Proses/metrik child terpisah belum ada; hanya CPU/RAM sistem, tanpa imputasi0.
- Depth distributed bukan BFS ketat. Default depth300 cocok dengan graf300.
- Satu ulangan300 lokal tidak mengukur kestabilan; Full3x yang diuji lokal memakai
  workload20, sehingga Full3x300 fisik tetap perlu dijalankan praktikum.
- Timestamp wall clock antarlaptop tidak diasumsikan sinkron; durasi memakai
  clock monotonik Master, timestamp Worker hanya bukti pendukung.
- Instalasi paket tidak membundel Python/wheel/venv; siapkan akses pip sebelum sesi.

Perintah setup, operasional sekali jalan, diagnosis dan metrik ada di README.md;
checklist fisik dan adegan video ada di RUNBOOK_DEMO.md. Jangan memakai waktu
validasi lokal sebagai angka hasil sepuluh laptop fisik.
