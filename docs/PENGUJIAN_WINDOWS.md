# Pengujian Windows v3

Panduan operasional terbaru ada pada README.md dan RUNBOOK_DEMO.md. Panduan ini
menggantikan prosedur mengetik ulang Master/Worker per run versi sebelumnya.

1. Master: buat .venv, install requirements.txt, jalankan .venv\Scripts\python.exe master.py.
2. Pilih IPv4 LAN adapter praktikum. Website deterministik dan TCP hidup otomatis.
3. Sembilan Worker: ekstrak paket final, buat venv masing-masing, install requirements.txt
   dalam ZIP, jalankan worker.py tanpa argumen, ketik IPv4 Master satu kali.
4. Menu 1: periksa sembilan hostname/IP dan kapasitas 2 proses atau lebih.
5. Default workload 300 halaman, delay .05, depth 300, CPU work 1; jangan ubah
   konfigurasi antara baseline dan konfigurasi yang dibandingkan.
6. Menu 8 Quick (1x) untuk pipeline, Full (3x) untuk data laporan, atau Custom.
   Pilihan subset harus eksplisit jika tidak tersedia sembilan Worker; skipped
   bukan sukses. Semua peserta dipilih deterministik berdasarkan hostname/ID.
7. Menu 9 untuk summary/grafik; hasil di folder benchmark unik yang ditampilkan.
8. Menu 0 untuk shutdown; Ctrl+C Worker hanya jika perlu menghentikan laptop itu.

Skenario individual: 2 sequential, 3 local parallel, 4 distributed, 5 scalability
1/2/4/6/9, 6 static/dynamic dengan slowdown 4 pada peserta yang sama, 7 crash/hang.
Simulasi dikirim Master. Supervisor normal kembali standby setelah fault selesai.

Execution time memakai clock monotonik, Pool/koneksi dicatat sebagai setup terpisah.
Speedup = Tseq/T; efficiency = speedup/(total proses) × 100%; throughput = halaman
OK/T. CPU/memori adalah persen seluruh komputer. Recovery = deteksi sampai URL
terdampak berhasil; angka yang tidak tersedia tetap null. Definisi rinci dan
batas interpretasi ada di README.md.

Data lama tidak dicampur. Label physical_declared adalah deklarasi operator,
bukan verifikasi otomatis. Validasi beberapa Worker pada satu PC wajib tetap
berlabel local_validation. Keberhasilan dua laptop sebelum revisi berasal dari
keterangan pengguna, bukan bukti runtime versi final ini.
