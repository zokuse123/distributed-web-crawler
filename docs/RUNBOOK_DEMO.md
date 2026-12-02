# Runbook pengujian fisik dan video UAS (maksimal 5 menit)

## Sebelum sepuluh laptop berkumpul

- Satu laptop menjadi Master; sembilan lainnya Worker. Catat pemilik/hostname,
  spesifikasi CPU/RAM, OS, IP dan versi Python. Samakan paket v3 dan default 2
  proses. Jangan menganggap sembilan proses lokal sebagai sembilan laptop.
- Instal dependensi di masing-masing venv sebelum sesi; simpan ZIP Worker final
  di media berbagi. ZIP tidak berisi venv/wheel, sehingga pip membutuhkan akses
  paket atau wheel yang disiapkan secara terpisah untuk interpreter tujuan.
- Sambungkan ke Wi-Fi/LAN yang mengizinkan antarclient. Siapkan daya; cegah sleep.
  Siapkan izin Python di firewall melalui operator, bukan mematikan firewall.
- Pilih adapter Wi-Fi/Ethernet pada Master; cek ipconfig. Jangan mengandalkan IP
  hotspot lama atau memilih Ethernet virtual secara sembarangan.

## Eksekusi fisik

1. Master: `.\.venv\Scripts\python.exe master.py` (atau tambah --interactive
   --environment physical_declared untuk deklarasi provenance).
2. Pilih IP; lihat website siap, TCP 9000, HTTP 8000, dan folder hasil baru.
3. Sembilan laptop: `.\.venv\Scripts\python.exe worker.py`, ketik IP Master satu
   kali; hostname otomatis. Biarkan hidup sepanjang benchmark.
4. Dari Worker, Test-NetConnection IP_MASTER -Port 9000 dan -Port 8000 jika perlu.
   Ganti IP_MASTER dengan nilai aktual; ini bukan string yang diketik harfiah.
5. Menu 1: cocokkan sembilan hostname/IP dengan sembilan perangkat fisik;
   state STANDBY, sensor tersedia, kapasitas proses >=2, umur heartbeat wajar.
6. Menu 10: verifikasi default 300 halaman/.05 detik/depth300/proses2/CPUwork1.
7. Menu 8 Quick 1x: periksa 11 skenario lengkap, tanpa skipped/failed yang tidak
   diharapkan. Setelah setiap fault, sembilan supervisor sehat kembali standby.
8. Untuk data laporan, jalankan Full 3x atau Custom dengan konfigurasi tetap.
   Jika run gagal, catat alasan, pulihkan jaringan, mulai seri baru agar pembanding
   konsisten. Jangan menyebut skenario yang dilewati sebagai berhasil.
9. Menu 9: periksa summary.json/CSV/MD, delapan PNG dan file tiap run. Cocokkan
   workload, halaman OK=300, gagal=0, digest sesuai, jumlah peserta=1/2/4/6/9,
   total proses=2/4/8/12/18. Baseline valid diperlukan untuk speedup/efficiency.
10. Salin folder benchmark lengkap beserta daftar perangkat dan rekaman. Menu 0
    untuk shutdown bersih. Tidak perlu mengetik ulang Worker antar-run.

## Urutan video 5 menit

| Waktu | Adegan yang disarankan |
|---|---|
| 0:00–0:35 | Identitas kelompok/tema8, tampilan 10 laptop dan topologi 1+9 |
| 0:35–1:00 | Master sekali jalan, URL situs otomatis, menu1 sembilan hostname/IP |
| 1:00–1:35 | Sequential dan local parallel; jelaskan task URL dan Pool2 |
| 1:35–2:20 | Scalability 1/2/4/6/9; Worker cadangan standby, sesi berganti otomatis |
| 2:20–3:00 | Static vs dynamic, slowdown4 dikirim Master tanpa ubah perintah Worker |
| 3:00–3:50 | Crash/hang sesi, timeout, requeue, recovery; supervisor kembali standby |
| 3:50–4:35 | Summary/grafik: time, speedup, efficiency%, throughput, CPU/mem, recovery |
| 4:35–5:00 | Kesimpulan berbasis data fisik, keterbatasan, shutdown menu0 |

Gunakan hasil fisik yang benar-benar didapat. Untuk Full Benchmark yang lebih
lama, rekam persiapan dan cuplikan eksekusi lalu potong transisi/jeda, jangan
mengubah angka atau mengaku seluruh runtime berlangsung dalam durasi cuplikan.
Nyatakan crash/hang sebagai simulasi proses/sesi, bukan laptop dimatikan.

## Bahan BAB I–IV

- BAB I: masalah waktu crawling, tujuan dan batas workload deterministik/LAN.
- BAB II: Master–Worker, dekomposisi URL, multiprocessing, TCP, scheduling,
  heartbeat/lease/retry/requeue; definisi metrik di README.
- BAB III: topologi dan spesifikasi aktual 10 laptop, versi, parameter, peserta,
  protokol sesi/control, prosedur ulangan dan provenance.
- BAB IV: tabel per-run dan mean/SD, validasi halaman/digest, delapan grafik,
  recovery event, analisis bottleneck serta skenario gagal/skipped.
- Kesimpulan hanya dari eksperimen yang sah; pisahkan validasi lokal, keterangan
  pengguna tentang dua laptop versi sebelumnya, dan pengujian fisik final.
