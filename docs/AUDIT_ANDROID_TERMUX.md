> Catatan historis sebelum cleanup struktur. Untuk lokasi file terkini lihat [CLEANUP_AUDIT.md](CLEANUP_AUDIT.md); perintah operasi terbaru ada di [README utama](../README.md).

# Audit Worker Android/Termux v3 — 25 November 2026

Kesimpulan: protokol/core dapat tetap satu implementasi untuk Windows dan Android.
Dua ketidakcocokan utama diperbaiki: sensor/import psutil yang gagal tidak boleh
mematikan heartbeat, serta enumerasi proses ditolak tidak boleh membatalkan
cleanup child utama. Android memakai spawn dengan context Event/Queue/Pool yang
konsisten. Belum ada bukti eksekusi pada Redmi Pad2; semua hasil otomatis di bawah
berasal dari Windows11, Python3.14.0, psutil7.2.2.

## Audit dan bukti source sesudah perbaikan

| Aspek | Temuan / keputusan | Bukti |
|---|---|---|
| Python/ARM64 | Core pure-Python; ekstensi psutil harus build Android/Bionic, bukan wheel Windows/glibc. ABI tablet harus dibaca, tidak diasumsikan. | crawler_core.py:3–6; worker_platform.py:20–30; smoke_android.py mencetak machine/bits |
| Paket psutil | Root requirements.txt adalah Master (ada matplotlib); tidak untuk tablet. requirements.txt ZIP khusus Worker hanya psutil. Paket python-psutil aarch64 resmi terverifikasi7.2.2-2. | requirements.txt:1–3; README_ANDROID.md; indeks resmi pada referensi |
| TCP dan encoding | JSON-per-baris UTF-8 dan socket standar; protokol control/session tidak diubah. Tidak ada ketergantungan executable Windows. | common.py:4–22; worker.py:24–53; worker_supervisor.py:71–92 |
| Multiprocessing | Pool tetap dua proses default; Android spawn untuk menghindari pewarisan lock/socket dari supervisor multithread. Context sama dipakai untuk Process/Event dan Pool/Queue. Tidak ada fallback satu proses/thread. | worker_platform.py:52–59; worker.py:94–101; worker_supervisor.py:140–144 |
| Semaphore Android | Event/Queue/Pool tetap bergantung pada build Python Termux yang memiliki patch semaphore. Bukan sekadar kompatibilitas Linux. Smoke gagal nyata jika tidak didukung; operator perlu update/build resmi. | patch resmi Python Termux; smoke_android.py uji dua PID + Event/Queue |
| Persistent/reconnect | Supervisor dan lifecycle sesi tetap v3; registry terpisah dari sesi, peserta tetap dikunci Master. | worker_supervisor.py:71–171; worker.py:24–184 |
| /proc dan heartbeat | Import psutil dapat melempar PermissionError; cpu_percent dapat ditolak saat import/sampling. Sensor kini ditangani independen, satu gagal tidak membuang sensor lain. null bila unavailable; log dibatasi. | worker_platform.py:20–49; worker.py:13–14; worker_supervisor.py:101–110 |
| Sampel pertama CPU | psutil.cpu_percent pertama bukan pengukuran interval yang sah, sekarang null sampai interval berikutnya. Nol berikutnya boleh merupakan pembacaan aktual. | worker_platform.py:39–44 |
| Cleanup | Normal: cancel event, join lalu tutup child. Fallback menangani kegagalan enumerasi/proc tanpa menghentikan proses lain. Android sesi diisolasi ke process group; hanya group yang terbukti dipimpin PID sesi dikirimi SIGTERM. | worker_supervisor.py:34–68; worker_platform.py:62–84 |
| Slow/crash/hang | Konfigurasi dan threshold tidak diubah. Crash exit137 pada proses sesi, hang menonaktifkan HB sesi; supervisor tidak menjadi HB pengganti. | worker.py:133–156; worker_supervisor.py:19–31 |
| Signal | SIGINT parent untuk Ctrl+C, subprocess Pool mengabaikannya agar parent membersihkan. SIGTERM group hanya Android dan hanya own-session. SIGKILL OS tidak dapat ditangani. | worker.py:17–21; worker_platform.py:62–84 |
| Path/storage | Source harus di internal $HOME Termux; Download hanya transfer. Spawn/Popen memakai interpreter aktif. Tidak menyalin venv/.exe Windows. | smoke_android.py subprocess sys.executable; README_ANDROID.md |
| Hostname | Android dapat melaporkan hostname generik; UUID/IP tetap identitas registry. --name opsional untuk label tanpa mengubah default hostname. | worker_supervisor.py:72,179 |
| Android background | Phantom/CPU limit, battery optimization, Wi-Fi sleep dan thermal throttle masih dapat menghentikan/memperlambat proses. Wake lock bukan jaminan. Tidak disarankan root/ADB/security bypass. | dokumentasi resmi Termux; README_ANDROID.md bagian8 |

## Perubahan minimal

- worker.py: menggunakan helper sensor aman dan context Pool/Queue Android.
- worker_supervisor.py: heartbeat registry tidak memanggil psutil tanpa guard;
  psutil tidak menjadi syarat konektivitas; Process/Event memakai context konsisten;
  cleanup menerima kegagalan enumerasi dan hanya menarget child/group milik sesi.
- worker_platform.py baru: lazy safe import, pembacaan CPU/mem terpisah, deteksi
  Android, spawn, dan isolasi/fallback group Android.
- smoke_android.py baru: diagnosis dan runtime loopback untuk dijalankan di tablet.
- README_ANDROID.md baru; README.md/WORKER_WINDOWS.md ditambah rujukan source baru.
- Master, protokol, crawler_core.py, common.py, root requirements, algoritma
  scheduling/crawling serta rumus metrik tidak diubah untuk tambahan ini.

## Validasi yang benar-benar dilakukan (Windows, bukan Android)

1. validation/local_20261125_085958_cc38a2/checks.json:
   24 pemeriksaan lolos, 0 gagal, 3 dilewati (variasi4/6/9 tidak dijalankan).
   Regresi tiga supervisor, baseline sequential/local2, distributed1/2,
   static/dynamic3, slowdown/reset, crash/hang dengan requeue/recovery, standby
   setelah fault, semua sesi gagal, startup timeout, stale ID, reconnect, cleanup,
   dan output grafik. Variasi4/6/9 tidak diulang pada revisi ini; sebelumnya diuji v3.
2. validation/smoke_results_20261125_090154_998a68/result.json:
   smoke khusus Android dijalankan pada Windows untuk memeriksa script itu sendiri.
   Dua PID Pool, registry_hb1, session_hb4, satu fetch200 dan standby_again true.
   Field android=false dan machine=AMD64; jangan mengubahnya menjadi bukti ARM64.
3. validation/termux_metrics_2fd16686/checks.json:
   fault injection CPU PermissionError dan import psutil PermissionError pada
   subprocess Worker. Registry tetap sehat setelah9detik (>timeout8); crawling40
   halaman selesai, kembali standby, crash/hang tetap pulih. CPU null, RAM tetap
   aktual bila dapat dibaca; saat import ditolak keduanya null. Ini simulasi error
   akses, bukan hasil sensor Android yang dibuat-buat.
4. validation/termux_cleanup_77e7d8fb/check.json:
   fallback cleanup owned child dengan injeksi PermissionError saat enumerasi
   proses lolos. Process group/setsid Android sendiri BELUM diuji di perangkat.

Sintaks dan import Worker diperiksa pada Python3.14 Windows. Grammar Python3.12
juga diperiksa. Native C-extension Android, Bionic, syscall vendor, dan storage
permission tidak bisa dibuktikan melalui Windows.

## Bukti sumber paket resmi

Pada pemeriksaan langsung indeks repository:
- URL: https://packages.termux.dev/apt/termux-main/dists/stable/main/binary-aarch64/Packages.gz
- Package: python-psutil; Architecture: aarch64; Version:7.2.2-2.
- Depends: python, python-pip.
- Filename: pool/main/p/python-psutil/python-psutil_7.2.2-2_aarch64.deb.
- SHA256 tercantum indeks:61147cf1b656b58e61f0293d25ecde85ca1a20b25f8d57338d424b649cddbef0.

Resep build dan patch Python dapat diperiksa dari referensi resmi pada
README_ANDROID.md. Instal melalui pkg agar binary/dependensi sesuai ABI Python
Termux; tidak menginstal compiler atau matplotlib di tablet.

## Risiko dan langkah berikutnya

- Wajib menjalankan smoke di Termux aktual, uji TCP/HTTP laptop, lalu sesi nyata
  satu tablet dan campuran Windows/Android. Kirim result.json/log/JSON Master.
- Sensor dapat tetap null selamanya akibat pembatasan Android. Rata-rata CPU/RAM
  Master hanya mencakup peserta yang memiliki sampel; jelaskan missing coverage.
- Process group, semaphore, hostname dan SIGINT aktual Android belum tervalidasi.
  Jika proses utama/OS mati mendadak, orphan/cleanup tidak dapat dijamin.
- Bila fallback terpaksa menghentikan child dan baik enumerasi maupun group tidak
  dapat diverifikasi, subtree mungkin tidak dapat dibuktikan bersih. Jangan
  melanjutkan benchmark bila log cleanup menunjukkan masalah; kirim bukti.
- Android dapat membunuh Termux dengan signal9 atau throttling walaupun wake lock.
  Tidak ada root atau perubahan keamanan OS otomatis untuk melewati batas itu.
- Tablet merupakan node heterogen. Jangan melabelinya sebagai laptop Windows;
  catat model, ABI, OS, kapasitas, daya, suhu, dan peserta di laporan.
- Backup: rollback/before_termux_20261125_6e1371b0.zip. Paket Windows dan seluruh
  hasil lama dipertahankan; verifikasi SHA256 disimpan terpisah setelah packaging.


## Paket akhir

packages/worker_android_termux_v3.zip berisi delapan file: worker.py,
worker_supervisor.py, worker_platform.py, common.py, crawler_core.py,
smoke_android.py, requirements.txt (psutil saja), README_ANDROID.md. CRC dan
kesamaan source ZIP diperiksa. SHA256:
957cb4a679ed94de388ea5a8bf41f03082bf7d32c8402267b01bd450eb191219.
Manifest SHA256 menunjukkan604 artefak lama tidak berubah; bukti ada di
validation/termux_metrics_2fd16686/artifact_protection.json.
