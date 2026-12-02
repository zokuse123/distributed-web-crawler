# CLEANUP AUDIT ? Distributed Web Crawler v3

Tanggal: 25 November 2026. Prioritas: struktur rapi tanpa perubahan algoritma,
protokol, default pengujian, atau cara menjalankan program. Android tetap belum
diuji langsung di perangkat fisik. Tidak ada file yang dihapus permanen.

## Ringkasan

- Root sebelum: **84 file**; sesudah: **14 file**.
- Inventaris awal: **5634 file**, termasuk seluruh .venv (tidak dikecualikan).
- Backup lengkap sebelum pemindahan: **148,33MB input**, ZIP **69.259.995 byte**.
- **81 operasi pemindahan**, mencakup **212 file asli**. Pemindahan
  direktori membawa seluruh isinya; tidak menghapus duplikat atau cache permanen.
- Katalog isi awal: **213 record eksperimen**, 190 completed_recorded,
  15 failed_or_incomplete, 8 skipped. Label completion bukan
  jaminan kesetaraan workload/statistik atau pengujian fisik.
- Runtime inti dan seluruh ZIP paket dipertahankan byte-identik. Validator hanya
  mendapat adapter import/cwd/path helper karena dipindah. Dokumentasi diperbarui.

## Struktur sebelum dan sesudah

Sebelum (root memiliki84 file):

```text
dwc/
  *.py (runtime + validator + analisis legacy)
  hasil_*.json + hasil_*.pages.jsonl
  worker_*_9w.log + worker_*_9w_error.log
  *.md, *.sh, hosts.txt, requirements*.txt
  .venv/, __pycache__/
  backup_hasil_pengujian/, report_assets_local/
  packages/, results/, results_local/, validation/, rollback/
```

Sesudah:

```text
dwc/
  master.py, console_master.py, benchmark_report.py
  worker.py, worker_supervisor.py, worker_platform.py
  common.py, crawler_core.py, sequential.py, testsite.py, smoke_android.py
  requirements.txt, requirements-analysis.txt, README.md
  docs/                     panduan, audit dan catatan historis
    CLEANUP_AUDIT.md
    cleanup_20261125_1461836f/  inventaris, katalog, ledger, bukti integritas
  tests/                    validator + helper, tidak masuk runtime
  scripts/analyze.py        analisis format legacy
  archive/
    experiments/lan_unverified/{completed_recorded,failed_or_incomplete}/
    logs/legacy_9workers/
    legacy_scripts/          tiga Bash + hosts contoh
    historical_backups/backup_hasil_pengujian/
    cache_snapshot/root___pycache__/
    startup_only_runs/       direktori startup lama yang kosong
  results/lan_unverified/    benchmark LAN dengan provenance belum terverifikasi
  results_local/
    legacy_import/completed_recorded/
    report_assets_legacy/
    ...hasil lokal lama yang sudah ada...
  validation/
    failed_attempts/         dua percobaan dengan checklist gagal
    local_20261125_133048_b58c67/   validasi cleanup baru
    cleanup_venv_ed8e1b20/         validasi interpreter .venv baru
    ...bukti validasi lain tetap...
  packages/                 seluruh ZIP Windows dan Android tetap
  rollback/                 seluruh backup lama + backup cleanup lengkap
  .venv/                    tetap, byte tidak diubah
```

Inventaris rekursif per-file dan SHA256 ada di
[cleanup_20261125_1461836f/inventory_before.csv](cleanup_20261125_1461836f/inventory_before.csv)
dan inventory_after.csv. Struktur sebelum di atas merangkum level root; path
setiap file sebelum/sesudah tersedia pada ledger, termasuk isi folder yang dipindah.

## File wajib dan dependensi aktual

| Kelompok | Wajib dipertahankan / hubungan |
|---|---|
| Master interaktif | master.py -> console_master.py -> benchmark_report.py, sequential.py, testsite.py; master/common/crawler_core membentuk scheduler. psutil dan matplotlib dari requirements utama. |
| Worker managed Windows/Android | worker.py -> worker_supervisor.py -> worker_platform.py; common.py dan crawler_core.py. psutil untuk metrik bila tersedia; tanpa akses metrik heartbeat tetap berjalan. Tidak perlu matplotlib. |
| Website otomatis | testsite.py diimpor console_master; tetap di root. |
| Baseline | sequential.py diimpor console_master; tetap di root. |
| Grafik v3 | benchmark_report.py diimpor console_master; tetap di root. |
| Smoke Android | smoke_android.py memakai Path(__file__).with_name('worker.py'); sengaja tetap di root agar tidak merusak path dan paket Android. |
| Analisis legacy | scripts/analyze.py memakai glob/path dari cwd, tidak diimpor runtime. CLI sekarang python scripts/analyze.py DIR_HASIL DIR_LAPORAN_BARU. |
| Test/helper | tests/validate_runtime.py memanggil helper subprocess di tests/validate_interrupt_worker.py melalui path absolut berbasis __file__; root ditambahkan ke sys.path. Harness lain mengimpor tests.validate_runtime. |
| Konfigurasi | requirements.txt dan requirements-analysis.txt tetap di root; hosts.txt hanya untuk shell lama, bukan konfigurasi menu v3. |

Graf import statis seluruh source sebelum cleanup tersimpan di import_graph.json.
Import dinamis dalam fungsi juga ditelusuri melalui AST; pemanggilan subprocess,
__file__, cwd, script dan rujukan docs diperiksa. Tidak ada perubahan fitur wajib.

## Klasifikasi berdasarkan isi, bukan nama

1. **Hasil lokal:** seed/URL JSONL127.0.0.1, environment=local_validation atau peer
   loopback. Root hasil lokal dipindahkan sebagai pasangan ke
   results_local/legacy_import/completed_recorded/. Dua backup baseline tanpa
   seed/JSONL diidentifikasi lokal melalui SHA256 yang identik dengan hasil lokal.
2. **Kandidat LAN:** hasil_fisik_1worker_20261124_135651.json benar-benar mencatat
   completed,300 OK,0 gagal dan target172.31.146.240, tetapi peer IP perangkat
   tidak tercatat. Disimpan dalam archive/experiments/lan_unverified/completed_recorded/.
   Ini kandidat bukti fisik, bukan verifikasi otomatis jumlah laptop.
3. **Nama fisik tetapi gagal:** hasil_fisik_1worker_dynamic_run1, run2, dan
   hasil_fisik_9worker mencatat aborted/startup timeout,0 Worker terdaftar,0 halaman.
   Dipisahkan ke lan_unverified/failed_or_incomplete/. Nama9worker bukan bukti9 laptop.
4. **Benchmark v3 LAN aktif:** benchmark_20261125_071517_a49224 memuat3 run sukses
   (seq/local2/dist1), environment=unverified. Peer Worker dist1 sama dengan IP
   Master192.168.18.5, sehingga tidak membuktikan dua perangkat. Kini di
   results/lan_unverified/, tidak dicampur dengan data loopback lokal.
5. **Validasi gagal:** local_20261124_152409_5ea6eb dan
   local_20261124_152802_05f0f8 mengandung passed=false/exception; seluruh folder
   dipindah ke validation/failed_attempts/. Abort yang sengaja diuji dalam suite
   sukses tetap bersama konteks validasinya, tidak disalahartikan sebagai regresi.
6. **Duplikat:** salinan hasil, source dalam fixture/ZIP, cache dan file kosong
   dicatat di duplicates.csv. Tidak ada deduplikasi dengan penghapusan.
7. **Log:**18 log9Worker dipindah ke archive/logs/legacy_9workers/. Error log kosong
   tetap disimpan; log join/selesai tidak membuktikan topologi fisik.
8. **Shell legacy:** run_cluster.sh, fault_lb_test.sh, local_validation.sh serta
   hosts.txt disimpan bersama. Menggunakan Bash/SSH/pkill/path Linux; tidak
   dipanggil program v3. Byte dan path historis di dalamnya tidak dimodifikasi;
   jangan langsung menjalankan arsip tanpa mempersiapkan path/dependensinya.
9. **Docs aktif:** README utama; docs/WORKER_WINDOWS.md, README_ANDROID.md dan
   RUNBOOK_DEMO.md. PENGUJIAN_WINDOWS.md adalah ringkasan yang tumpang-tindih namun
   dipertahankan. FINALISASI/VALIDASI_FINAL/AUDIT_ANDROID adalah catatan tahap lama;
   diberi pemberitahuan bahwa tata letak historisnya bukan struktur terbaru.
10. **Cache/lingkungan:** root __pycache__ dipindah sebagai snapshot. Cache dapat
    muncul kembali saat Python dijalankan normal. .venv tidak dipindah/diedit.
11. **Backup/ZIP:** semua rollback dan ZIP lama tetap ada. Paket tidak di-repack
    karena source runtime tidak berubah; empat ZIP lulus CRC dan SHA256 identik.

Katalog lengkap213 record: experiment_catalog.csv/JSON. Tidak ada record yang
menunjukkan mismatch jumlah baris JSONL vs pages_ok yang dilaporkan; skipped atau
metrik yang tidak dilaporkan diberi not_reported, bukan diisi angka palsu.
Hasil selesai30 halaman tidak otomatis sebanding dengan300 halaman; data lokal
lama bukan baseline fisik dan tidak digabung untuk menghitung speedup baru.

## Seluruh pemindahan dan file legacy

- [moves.csv](cleanup_20261125_1461836f/moves.csv):81 operasi, alasan dan lokasi baru.
- [file_locations.csv](cleanup_20261125_1461836f/file_locations.csv):5634 file asli,
  path sebelum/sesudah dan SHA256, termasuk setiap isi direktori yang dipindah.
- [classification_before.csv](cleanup_20261125_1461836f/classification_before.csv):
  klasifikasi setiap file; .venv adalah dependency lingkungan, bukan source proyek.
- [experiment_catalog.csv](cleanup_20261125_1461836f/experiment_catalog.csv): status,
  provenance, pasangan JSONL, konteks validasi dan lokasi kini.
- [duplicates.csv](cleanup_20261125_1461836f/duplicates.csv): kelompok byte-identik
  sebelum cleanup; tidak menganggap nama mirip sebagai duplikat.

Tidak ada file berstatus ambigu yang dibuang. JSON/log menyimpan nilai path asli
untuk provenance; path itu bukan perintah yang otomatis dijalankan. Gunakan ledger
untuk mencari lokasi baru. Manifest backup lama sengaja tidak ditulis ulang.

## Perubahan source

Runtime inti: **nol perubahan byte**, termasuk Master, Worker, helper platform,
core, baseline, testsite dan report. Default konfigurasi tidak diubah.

Validator yang dipindah mendapat penyesuaian sys.path/cwd/import dan path helper
subprocess saja. tests/__init__.py baru menghindari ambiguitas package tests.
Tidak ada perubahan algoritma pengujian. scripts/analyze.py dipindah byte-identik.
Dokumentasi/link diperbarui; seluruh edit yang disengaja dirinci pada
preservation_check.json. Script Bash dan hasil eksperimen tidak diedit.

## Backup dan rollback

Backup **sebelum** perubahan:
`rollback/workspace_before_cleanup_20261125_1461836f.zip`.

Backup mencakup seluruh5634 file termasuk .venv, cache, hasil, log, paket dan
rollback yang sudah ada pada saat snapshot. CRC backup diperiksa. Inventaris
SHA256 lengkap ada di inventory_before.json. Backup dirinya sendiri dan file
bukti cleanup yang baru dibuat tentu bukan bagian dari snapshot awal.

Jika perlu rollback, ekstrak ke **folder salinan baru**, jangan menimpa workspace
atau menghapus folder saat proses aktif. Gunakan moves.csv secara terbalik hanya
setelah memeriksa konflik nama; backup menyimpan byte source/docs asli. Tidak ada
penghapusan atau rollback destruktif otomatis.

## Validasi sesudah cleanup

- Sintaks18 file Python runtime/test/script dan import modul/dependensi diperiksa.
  Import analyze tidak dieksekusi top-level karena akan menulis laporan; dependency
  import-nya diperiksa terpisah, sementara sintaksnya di-compile dalam memori.
- tests/validate_runtime.py --workers2 --extended:
  **31 pass,0 fail,3 skipped**. Skip hanya variasi4/6/9 karena dua supervisor lokal.
  Startup Master/Worker, registry, seq/local/distributed, standby, static/dynamic,
  slowdown, crash/hang, all-fail, timeout, stale session, reconnect, chart8PNG,
  helper interrupt pada lokasi tests/, noargs startup serta cleanup lolos.
- Bukti: validation/local_20261125_133048_b58c67/checks.json dan benchmark/.
  Abort/skip negatif yang memang diuji tidak diklaim sebagai benchmark sukses.
- Interpreter .venv: import utama lolos; startup Master dan Worker tanpa argumen
  sisi Worker, crawling20/0 gagal, kembali standby serta shutdown lolos.
  Bukti: validation/cleanup_venv_ed8e1b20/checks.json.
- Empat ZIP Windows/Android lulus CRC; hash sama dengan sebelum cleanup. Tidak
  mengklaim menjalankan Android fisik hanya dari pemeriksaan ZIP.
- Semua5634 file asli ditemukan pada lokasi hasil pemetaan; tidak ada perubahan
  tak terduga pada data/runtime/.venv. Bukti final preservation_check.json.
- Tidak ada proses Python lain dihentikan, jaringan/firewall diubah, atau hasil
  lama ditimpa. Output validasi baru terpisah, bukan digabung benchmark lama.

## Cara menjalankan (tetap)

Dari folder proyek Master Windows:

```powershell
.\.venv\Scripts\python.exe master.py
```

Worker Windows dari folder proyek/paket:

```powershell
.\.venv\Scripts\python.exe worker.py
```

Worker Android dari folder internal Termux yang sudah diekstrak:

```bash
python worker.py
```

Tidak ada langkah pengoperasian tambahan. Tests dijalankan oleh pengembang dari
root memakai `.\.venv\Scripts\python.exe tests/validate_runtime.py ...`.
Untuk demo gunakan [RUNBOOK_DEMO.md](RUNBOOK_DEMO.md); untuk Android gunakan
[README_ANDROID.md](README_ANDROID.md). Android masih memerlukan bukti tablet nyata.
