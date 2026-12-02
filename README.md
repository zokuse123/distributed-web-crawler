# Distributed Web Crawler — UAS KPT (v3)

Luaran **Tema 08, Kelas CD**, mata kuliah **Komputasi Paralel dan Sistem Terdistribusi**.
Program Studi Informatika, Fakultas Teknik, Universitas Siliwangi,
Tahun Akademik **2026/2027**.
Dosen Pengampu: **Ir. Rohmat Gunawan, S.T., M.T., MCE.**

Kelompok terdiri dari tiga anggota, diurutkan berdasarkan NPM:

| Anggota | NPM |
|---|---|
| Alif Tsabitul'Azmi Juanda | 247006111078 |
| Gema Rais Akbar Pratama | 247006111107 |
| Galang Maulid Nugraha | 247006111109 |

Proyek telah diuji pada **25 November 2026** di Laboratorium Jaringan Komputer
Universitas Siliwangi menggunakan **10 komputer fisik: satu Master dan sembilan Worker**,
sesuai keterangan kelompok. Metadata merekam sembilan endpoint Worker berbeda;
field `environment=unverified` tetap dipertahankan, bukan diubah menjadi verifikasi
otomatis. Android Termux belum selesai divalidasi pada perangkat fisik.

## Mendapatkan source code

```powershell
git clone https://github.com/zokuse123/distributed-web-crawler.git
cd distributed-web-crawler
```

Alternatif: pilih **Code → Download ZIP**, ekstrak, lalu buka PowerShell di folder
proyek. Git diperlukan untuk clone; menjalankan sistem cukup dengan Python dan dependensinya.

Crawler Master–Worker melalui TCP untuk 1 Master dan 9 Worker fisik. Master
membagi frontier menjadi batch URL; setiap Worker memproses batch dengan Pool
multiprocessing. Static partitioning, dynamic shared queue, EWMA throughput,
heartbeat sesi, lease, retry, requeue, baseline dan evaluasi tetap tersedia.

**Default:** 300 halaman deterministik, delay 0,05 detik, 2 proses/Worker,
website 8000, TCP 9000. Website lokal dikelola otomatis oleh Master.
Tidak memakai situs publik sebagai target default.

## Instalasi Master

Gunakan PowerShell pada folder proyek. Python 3.12–3.14 ditargetkan; runtime lokal
yang diuji adalah 3.14.0. Grammar 3.12 diperiksa, tetapi runtime 3.12/3.13 belum
dijalankan di mesin ini. Samakan versi Python dan dependensi antarlaptop.
Master memakai psutil untuk sensor/adaptor dan matplotlib untuk grafik.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe master.py
```

`python master.py` juga berfungsi jika python menunjuk interpreter yang memiliki
dependensi. Memakai interpreter .venv secara eksplisit menghindari salah Python.

Pilih IPv4 adapter Wi-Fi/Ethernet praktikum. Nama adapter virtual/VPN ditandai;
program tidak memilihnya diam-diam. Periksa dengan `ipconfig` karena klasifikasi
nama adapter tidak selalu pasti. Alamat, port, URL website yang sudah diprobe,
dan folder hasil ditampilkan. Localhost/127.0.0.1 hanya untuk validasi satu mesin;
0.0.0.0 bukan alamat yang diketik pada laptop Worker.

## Instalasi Worker (salin sekaligus)

Ekstrak ZIP final ke satu folder, buka PowerShell pada folder tersebut:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe worker.py
```

Ketik IP LAN Master satu kali (atau IP:port). Hostname otomatis; kapasitas default
2 proses. Biarkan terminal terbuka selama seluruh rangkaian. Requirements dalam
ZIP Worker hanya berisi psutil; matplotlib tidak dibutuhkan Worker.

CLI noninteraktif:

```powershell
$MasterIP = Read-Host 'IPv4 LAN Master'
.\.venv\Scripts\python.exe worker.py --managed --master "${MasterIP}:9000" --procs 2
```

Jangan menyalin .venv antarlaptop. Jika modul tidak ditemukan, ulangi pip dengan
interpreter .venv yang sama, bukan pip global. Jika py tidak tersedia, gunakan
interpreter Python yang benar untuk membuat venv.

## Jaringan dan troubleshooting

Satu laptop Master dan sembilan Worker harus berada pada LAN/Wi-Fi yang
mengizinkan komunikasi antarclient. Catat hostname fisik, IP, CPU, RAM, OS,
versi Python dan `python -m pip freeze`. Satu laptop tidak boleh dihitung sebagai
beberapa komputer fisik hanya karena menjalankan beberapa proses Worker.

Dari Worker:

```powershell
$MasterIP = Read-Host 'IPv4 LAN Master'
Test-NetConnection $MasterIP -Port 9000
Test-NetConnection $MasterIP -Port 8000
Invoke-WebRequest "http://${MasterIP}:8000/page/0" -UseBasicParsing
```

Jika gagal, periksa IP DHCP terbaru, subnet/SSID, AP/client isolation, izin Python
pada Windows Firewall untuk profil praktikum, serta listener Master. Jangan
menonaktifkan firewall seluruhnya. Program tidak mengubah jaringan, firewall,
VirtualBox, VPN, atau OS. Port konflik dilaporkan tanpa mematikan proses lain;
pilih port lain melalui CLI. Hindari sleep/pergantian Wi-Fi; gunakan daya stabil.

## Menu Master

1. Daftar/status Worker: nomor, hostname, IP, kapasitas, status, task, halaman OK,
   CPU/memori dan umur heartbeat. Registry tetap hidup saat input menu menunggu.
2. Sequential: baseline satu proses di Master.
3. Local parallel: Pool di Master, default dua proses.
4. Distributed: jumlah Worker dipilih, default dynamic.
5. Scalability: 1/2/4/6/9 Worker dan ulangan yang dipilih. Kekurangan Worker harus
   disetujui sebagai subset; skenario yang tidak bisa dijalankan dicatat skipped.
6. Static vs dynamic: peserta dan workload sama; Worker terakhir diperlambat 4x
   melalui konfigurasi sesi, tanpa mengetik ulang perintah Worker.
7. Fault tolerance: crash dan hang, target pertama pada urutan peserta.
8. Semua pengujian: 11 skenario; Quick 1x, Full 3x, Custom. Kekurangan sembilan
   Worker memberi pilihan tunggu/subset/batal. Kegagalan tersimpan dengan alasan;
   operator memilih melanjutkan atau berhenti.
9. Hasil/grafik: ringkasan dan delapan grafik untuk benchmark saat ini. Buka file
   secara manual dari lokasi yang ditampilkan.
10. Pengaturan: pages, delay, words, max-depth, proses, CPU work, timeout,
    heartbeat timeout, lease, fault_after dan batas waktu run. Website di-restart
    terkendali sebelum run baru. Buat baseline baru bila workload berubah.
0. Keluar: shutdown server milik Master dan kirim shutdown kepada supervisor.

Peserta dipilih deterministik menurut hostname lalu ID instance: N pertama yang
sehat, standby dan berkapasitas cukup. Gunakan hostname unik; jangan restart
supervisor di tengah seri pembandingan. Status registry dan task sebenarnya
menentukan monitoring; tidak ada dummy CPU/progress.

## Sesi dan fault tolerance

Setiap run mendapat ID dan scheduler baru. Peserta terkunci; Worker tambahan
standby, tidak masuk metrik, dan tidak mengisi slot gagal secara diam-diam.
Channel, thread receiver/heartbeat, Pool, counter, serta konfigurasi simulasi
baru dibuat setiap sesi. ID sesi lama ditolak. Reconnect biasa memakai jeda
3–5 detik; task sesi gagal tidak hidup kembali pada sesi yang sama.

Supervisor memegang koneksi registry. Proses eksekusi sesi memegang koneksi dan
heartbeat yang berbeda: heartbeat registry tidak menggantikan heartbeat sesi.
Crash mengakhiri proses sesi dengan exit 137. Hang menghentikan heartbeat sesi
sampai run berakhir dan supervisor membatalkannya. Task direqueue ke peserta
sehat. Setelah fault selesai, supervisor membersihkan child dan kembali standby.
Jika semua sesi gagal, Master abort terkendali dan kembali ke menu.

Default fault_after=0: target gagal pada task pertama yang diterimanya. Khusus
skenario fault, task pertama diarahkan ke target agar simulasi benar-benar
terpicu. Scheduler normal tidak diberi prioritas itu. Threshold lebih besar
bisa tidak terpicu pada workload kecil; hasil diberi fault_not_triggered.
Jenis, target, threshold dan slowdown direkam. Ini simulasi kegagalan proses/sesi,
bukan bukti laptop fisik benar-benar mati.

Status Worker: STANDBY, CONNECTED, PROCESSING, COMPLETED, DISCONNECTED, FAILED.
COMPLETED berarti sesi selesai, bukan jaminan semua URL sukses. Periksa status
laporan. Ctrl+C pada Worker membersihkan proses anak miliknya dan keluar.
Gunakan menu 0 pada Master. Tidak ada penghentian massal Python.

## Hasil dan validitas evaluasi

```text
results/benchmark_TIMESTAMP_ID/
  sequential/*.json + *.pages.jsonl
  local_parallel/*.json + *.pages.jsonl
  scalability/*.json + *.pages.jsonl
  load_balancing/*.json + *.pages.jsonl
  fault_tolerance/*.json + *.pages.jsonl
  summary.json, summary.csv, summary.md
  charts/ (time, speedup, efficiency, throughput, cpu, memory, LB, recovery)
```

Setiap run memuat versi, ID, timestamp dengan zona waktu mesin, workload,
peserta/hostname/IP, ulangan, simulasi, status dan alasan gagal. Environment adalah
unverified, local_validation, atau physical_declared. Physical_declared adalah
deklarasi operator, bukan verifikasi otomatis laptop. Untuk sesi fisik gunakan
`master.py --interactive --environment physical_declared`.

- Execution time: clock monotonik; distributed mulai dispatch pertama setelah
  seluruh Pool siap hingga frontier selesai/abort. Baseline mulai loop sesudah
  Pool siap. Koneksi/Pool dicatat terpisah sebagai setup_time_s; cleanup, laporan
  dan grafik dikecualikan.
- Speedup: rata-rata waktu sequential sukses dengan workload dan digest URL/hash
  konten yang sama dibagi waktu run. Pembanding tidak sah menjadi None.
- Efficiency (%): speedup dibagi jumlah proses pemrosesan, dikali 100. Untuk
  distributed, N × proses per Worker. Field cores adalah jumlah proses Pool,
  bukan core fisik; tidak disamakan dengan efisiensi per laptop.
- Throughput: URL berhasil unik dibagi execution time, satuan halaman/detik.
- CPU/memori: persen seluruh komputer dari psutil, bukan khusus crawler. Rata-rata
  per peserta lalu rata-rata peserta yang memiliki sampel; standby tidak dihitung.
  Interval sesi 0,5 detik dan baseline 0,2 detik. Tanpa sampel menjadi null.
- Recovery: dari deteksi hingga semua URL inflight terdampak berhasil kembali.
  Disimpan pula observasi simulasi, deteksi, requeue, task/URL terdampak, pending
  dan status recovery. Worker wall time tidak sinkron antarlaptop; durasi valid
  memakai clock monotonik Master. Tidak tersedia/gagal tidak diganti nol.

Grafik memisahkan workload, jumlah proses dan kelompok peserta; ulangan memakai
mean dan SD sampel bila n>=2. Satu ulangan tidak membuktikan kestabilan. Baseline
tidak retry seperti distributed, sehingga bandingkan run normal tanpa error HTTP.
Jalur HTTP baseline pada Master berbeda dari Worker fisik. Situs uji di Master
serta Wi-Fi dapat menjadi bottleneck. Data versi sebelumnya tidak dicampur.

## CLI/otomasi dan kompatibilitas

```powershell
$MasterIP = Read-Host 'IPv4 LAN Master'
.\.venv\Scripts\python.exe master.py --interactive --lan-ip $MasterIP --port 9000 --site-port 8000
# Otomasi setelah persiapan: menunggu 9 Worker hingga 60 detik.
.\.venv\Scripts\python.exe master.py --interactive --lan-ip $MasterIP --plan all --repetitions 3 --continue-on-error
```

--allow-subset harus eksplisit jika mengizinkan skip. --plan scalability hanya
menjalankan seri scalability. Tanpa --continue-on-error, kegagalan meminta input.
Gunakan --output-root folder_baru untuk tujuan khusus yang belum ada.

CLI legacy `master.py --seed ... --expected-workers N` dan
`worker.py --master ... [--persistent]` tetap ada untuk scheduler lama.
Jangan campur legacy dengan menu managed v3. Gunakan tanpa argumen/--managed pada
Worker menu v3. Skrip .sh lama tetap ada sebagai workflow Linux historis.

## Struktur source

| File | Tanggung jawab |
|---|---|
| master.py | Entry point, frontier, scheduler, retry/requeue, metrik sesi |
| console_master.py | Registry, routing TCP, menu, website, orkestrasi benchmark |
| worker.py | Entry point, eksekusi batch dan Pool per sesi |
| worker_supervisor.py | Supervisor, reconnect, start/end sesi dan cleanup child |
| worker_platform.py | Sensor lintas platform, context multiprocessing dan cleanup |
| smoke_android.py | Pemeriksaan manual kompatibilitas Android/Termux |
| common.py | JSON-per-baris TCP, close resource, clock monotonik |
| crawler_core.py | Fetch HTTP, link parsing dan analisis teks |
| testsite.py | Situs deterministik dan HTTP server |
| sequential.py | Sequential dan local parallel |
| benchmark_report.py | Hasil v3, pemeriksaan pembanding dan grafik |
| scripts/analyze.py | Analisis format legacy |
| tests/validate_runtime.py | Runtime lokal terkontrol |
| tests/validate_interrupt_worker.py | Helper injeksi KeyboardInterrupt validasi |

Folder `docs/` berisi panduan teknis; `tests/` berisi validator lokal dan
`scripts/analyze.py` adalah analisis format legacy, bukan pembaca hasil v3.
`packages/` berisi distribusi Worker Windows dan Android yang modul Python-nya
identik dengan source aktif. Hanya dua sesi fisik final diterbitkan di `results/`.
Backup, arsip, hasil lokal dan direktori validasi tidak disertakan di repository.

Validasi dapat diulang ketika memang ingin menjalankan pengujian:

```powershell
.\.venv\Scripts\python.exe tests/validate_runtime.py --workers 9 --representative
.\.venv\Scripts\python.exe tests/validate_runtime.py --workers 9 --extended
```

Hasil berada di validation/local_TIMESTAMP_ID/, bukan bukti pengujian fisik.
Lihat [VALIDASI_FINAL.md](docs/VALIDASI_FINAL.md) untuk hasil aktual dan [RUNBOOK_DEMO.md](docs/RUNBOOK_DEMO.md) untuk demo.

## Batas sistem

Belum ada checkpoint/resume Master, TLS/autentikasi, batas ukuran pesan, robots
atau rate-limit situs publik, serta metrik khusus proses+child terpisah. Lease
merequeue batch tanpa membatalkan pekerjaan lama saat koneksi tetap hidup,
sehingga fetch duplikat mungkin terjadi. Pool macet tidak otomatis diganti;
batas durasi run mencegah menunggu selamanya. Depth distributed bukan BFS ketat;
default 300 cukup untuk situs 300 halaman. Hasil fisik 25 November dicantumkan di bagian berikut dan tetap dipisahkan
dari hasil validasi lokal. Pengujian berikutnya harus memakai folder hasil baru.


## Worker Android/Termux (tambahan 25 November 2026)

Lihat [README_ANDROID.md](docs/README_ANDROID.md) untuk Redmi Pad2 tanpa root dan
[AUDIT_ANDROID_TERMUX.md](docs/AUDIT_ANDROID_TERMUX.md) untuk batas kompatibilitas serta
hasil regresi Windows. ZIP baru: packages/worker_android_termux_v3.zip.
Source Worker Windows dan Android tetap sama, dengan helper worker_platform.py
untuk sensor yang dapat unavailable serta multiprocessing spawn khusus Android.
Jika memperbarui source Worker Windows, salin juga worker_platform.py; jangan
hanya mengganti worker.py. Paket Windows final di repository juga menyertakan worker_platform.py dan telah
diperiksa identik dengan source aktif. Protokol v3 dan Master tidak berubah.

Root requirements.txt adalah untuk Master. requirements.txt dalam paket Android
hanya psutil; instal melalui python-psutil dari repository Termux, tanpa matplotlib.
Android belum dinyatakan lulus sebelum hasil tablet dan sesi Master nyata tersedia.


## Hasil pengujian fisik final

Kedua sesi menggunakan workload 300 halaman, delay 0,05 detik, 1.500 kata,
max-depth 300, cpu_work 1 dan default dua proses per Worker. Setiap run
berstatus `completed`, dengan 300 halaman berhasil dan nol halaman gagal.
Sesi dipisahkan; angka berikut menggunakan seluruh observasi pada masing-masing
skenario, bukan hanya hasil tercepat. Semua field `repeat` asli bernilai 1;
run tambahan bukan pengulangan formal Full 3x.

| Sesi | Konteks | Jumlah run |
|---|---|---:|
| [S1](results/benchmark_20261125_155240_4e3047/summary.md) | Sebelum recording | 23 |
| [S2](results/benchmark_20261125_161609_76da22/summary.md) | Saat recording demonstrasi | 12 |

| Skenario | S1 waktu rata-rata (detik), n | S2 waktu rata-rata (detik), n |
|---|---:|---:|
| sequential | 18.845; n=2 | 18.662; n=1 |
| lp_p2 | 9.835; n=2 | 9.757; n=1 |
| dist_w9 | 2.969; n=3 | 2.700; n=2 |
| dist_w1 | 13.893; n=2 | 12.229; n=1 |
| dist_w2 | 7.761; n=2 | 6.640; n=1 |
| dist_w4 | 4.913; n=2 | 3.520; n=1 |
| dist_w6 | 3.538; n=2 | 2.712; n=1 |
| lb_static | 8.056; n=2 | 7.189; n=1 |
| lb_dynamic | 3.627; n=2 | 2.848; n=1 |
| fault_crash | 3.123; n=2 | 2.840; n=1 |
| fault_hang | 8.881; n=2 | 7.938; n=1 |

Nilai rata-rata di atas dihitung dari `time_s` pada summary.json asli,
dengan pembulatan tiga desimal untuk tampilan. Data per-run, JSONL hasil halaman,
summary CSV/JSON/Markdown dan grafik asli tersedia di setiap folder sesi.
Untuk metrik lain gunakan summary asli: speedup dihitung terhadap rata-rata
baseline sequential yang kompatibel di sesi yang sama; efficiency memakai
jumlah proses, bukan jumlah laptop. Variasi dan jumlah observasi harus selalu
dilaporkan bersama angka rata-rata.

Skenario fault menguji kegagalan proses sesi melalui crash/hang, bukan mematikan
laptop. Recovery menunjukkan pemulihan URL inflight terdampak setelah deteksi,
bukan waktu menyelesaikan seluruh sisa crawling. Tidak ada benchmark dijalankan
ulang dalam proses publikasi repository. Source aktif dipublikasikan sebagai
snapshot final; data lama tidak memiliki hash build sehingga kesamaan byte
source dengan waktu eksperimen tidak dapat dibuktikan dari metadata tersebut.

## Dokumentasi pendukung

- [Panduan Windows](docs/WORKER_WINDOWS.md) dan [pengujian Windows](docs/PENGUJIAN_WINDOWS.md).
- [Runbook demonstrasi](docs/RUNBOOK_DEMO.md).
- [Panduan Android/Termux](docs/README_ANDROID.md) dan [audit kompatibilitas](docs/AUDIT_ANDROID_TERMUX.md).
- [Validasi lokal](docs/VALIDASI_FINAL.md) dan [catatan finalisasi](docs/FINALISASI.md).
- [Audit cleanup](docs/CLEANUP_AUDIT.md): catatan historis; path backup/arsip/validasi
  yang disebut di dalamnya hanya berada di workspace pengembangan dan tidak
  disertakan di repository publik. Catatan validasi tersebut bukan hasil fisik baru.
- [Paket Worker Windows](packages/worker_windows_final_v3.zip) dan
  [paket Worker Android](packages/worker_android_termux_v3.zip).

Hasil asli mempertahankan IP LAN privat, hostname peserta dan path lingkungan
pengujian untuk provenance; alamat tersebut bukan konfigurasi yang harus
disalin pengguna. Tentukan IP LAN Master pada jaringan Anda sendiri. Tidak ada
kredensial jaringan yang diperlukan dalam repository.
