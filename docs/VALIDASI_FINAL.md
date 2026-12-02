> Catatan historis sebelum cleanup struktur. Untuk lokasi file terkini lihat [CLEANUP_AUDIT.md](CLEANUP_AUDIT.md); perintah operasi terbaru ada di [README utama](../README.md).

# Validasi final v3 — bukti aktual

Seluruh validasi di bawah dijalankan lokal pada SATU komputer Windows, Python
3.14.0, psutil 7.2.2, matplotlib 3.10.9. Sembilan Worker berarti sembilan proses
supervisor lokal dengan dua proses Pool per sesi, bukan sembilan laptop fisik.
Pengujian fisik versi final belum dilakukan. Keberhasilan dua laptop sebelum
Persistent Mode adalah keterangan pengguna, bukan pengujian ulang versi final.

## Bukti utama

| Direktori | Cakupan dan hasil |
|---|---|
| validation/local_20261124_152549_78451e/ | 36/36 pemeriksaan lolos; smoke40 dan regresi300; 9 supervisor yang sama sepanjang sesi; output checks.json dan benchmark/ |
| validation/local_20261124_153126_217e2f/ | 36/36 pemeriksaan lolos; smoke40, Quick11 skenario, noargs Worker, konflik port, interrupt, reconnect, cleanup |
| validation/benchmark_modes_fccc10ca/ | Full33 run (11 skenario ×3) seluruhnya sukses pada workload20; subset11 dengan 3 skipped eksplisit; cleanup lolos |
| validation/package_be4dd1af/ | Worker dari ZIP yang diekstrak terisolasi, PYTHONPATH kosong: noargs, registry, crawling20/0 gagal, kembali standby dan shutdown lolos |

File tambahan pada validasi terakhir:
- master_noargs_check.json dan master_noargs.log: entry point persis tanpa
  argumen, pemilihan IP interaktif, website otomatis dan menu0 lolos.
- cli_subset_check.json: otomasi scalability tanpa Worker menghasilkan lima
  skipped dan exit code1, bukan klaim keberhasilan rangkaian lengkap.
- protected_artifacts_check.json: 110 artefak lama tetap sama berdasarkan SHA256.

## Skenario yang benar-benar diuji

- Website otomatis diprobe HTTP; menu aktif tanpa restart Master.
- Registry standby, hostname/ID, heartbeat kontrol terpisah dari sesi.
- Sequential dan local parallel, peserta 1/2/4/6/9, Worker ekstra standby.
- ID sesi unik, pergantian beberapa sesi, digest URL/konten cocok baseline.
- Static/dynamic, slowdown4 dari Master, reset slowdown pada sesi berikutnya.
- Crash proses sesi dan hang heartbeat; requeue dan recovery benar-benar terjadi;
  supervisor yang gagal kembali standby tanpa dijalankan ulang.
- Semua Worker sesi gagal: aborted dengan URL tertunda, bukan sukses.
- Startup timeout nyata melalui CLI legacy tanpa Worker (exit1).
- ID sesi lama ditolak oleh listener.
- Reconnect registry biasa dan sesi baru setelah reconnect.
- Ringkasan CSV/JSON/MD dan delapan PNG; grafik diperiksa secara visual.
- Port konflik Windows tidak merebut listener aktif setelah perbaikan exclusive bind.
- Noargs Worker, Master interaktif CLI dan Master persis tanpa argumen.
- KeyboardInterrupt diinjeksi melalui _thread.interrupt_main saat standby,
  processing, dan hang; subtree proses milik helper diperiksa sudah berhenti.
  Ini bukan penekanan tombol Ctrl+C fisik pada semua versi terminal Windows.
- Seluruh proses supervisor milik validasi keluar saat cleanup. Tidak ada
  penghentian proses Python lain atau perubahan firewall/jaringan.

## Angka regresi 300 halaman (satu ulangan lokal)

Delay .05 detik, words1500, depth300, CPUwork1, proses2/Worker. Semua baris
berhasil300, gagal0, dengan digest konten/URL yang sama pada seri ini.

| Skenario | Waktu crawling (detik) |
|---|---:|
| Sequential | 17.333 |
| Local parallel2 | 9.154 |
| Distributed1 | 9.466 |
| Distributed2 | 4.693 |
| Distributed4 | 2.528 |
| Distributed6 | 1.806 |
| Distributed9 | 1.398 |

Ini angka validasi lokal, bukan hasil Wi-Fi/10 laptop dan bukan bukti kestabilan
statistik. Full3x dijalankan pada workload20 untuk memeriksa alur pengulangan,
bukan menggantikan benchmark fisik300 tiga ulangan.

Pada smoke40 final, contoh recovery tersimpan:
- Crash dua peserta: 1 URL di-requeue, detect delay .007 detik, recovery .054 detik.
- Hang dua peserta: 1 URL di-requeue, detect delay1.559 detik, recovery .128 detik.
Heartbeat timeout validasi dipersingkat menjadi1.5 detik; default operasional5
bukan angka yang diuji pada smoke ini. Seluruh timestamp/durasi ada di file run.

## Kegagalan selama pengembangan yang tidak disembunyikan

- local_20261124_152409_5ea6eb: fault crash tidak terpicu karena batch terakhir
  selesai sebelum threshold. Skenario diperbaiki dengan konfigurasi fault_kind,
  threshold0 dan pengiriman task pertama ke target khusus skenario fault.
- local_20261124_152802_05f0f8: pemeriksaan konflik port gagal; Windows mengizinkan
  bind kedua dengan SO_REUSEADDR. TCP/HTTP kemudian memakai SO_EXCLUSIVEADDRUSE
  pada Windows. Validasi final217e2f mengonfirmasi konflik ditolak.
- Direktori percobaan awal tetap disimpan. Jangan gunakan percobaan gagal tersebut
  sebagai data final laporan.

## Batas verifikasi

Belum diuji: Wi-Fi nyata sembilan Worker, variasi driver firewall/AP, laptop
sleep/mati, runtime Python3.12/3.13, sustained benchmark fisik panjang, dan Ctrl+C
fisik pada semua terminal. Belum ada checkpoint, TLS/auth, metrik khusus proses,
pemulihan Pool macet, atau recovery event khusus lease. Lihat README untuk definisi.

Backup source awal: rollback/source_before_final_20261124_151735_757e4c.zip.
ZIP final: packages/worker_final_v3_20261124.zip.
SHA256 ZIP: 776f80afdbfbb71b4980cfccaa7e1d6a71cfccdf501bf554edfe1fe6a4f7b38b.
