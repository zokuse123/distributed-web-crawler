# Paket Worker v3 — Windows

Ekstrak seluruh ZIP ke satu folder lalu buka PowerShell di folder itu.
Gunakan Python 3.12–3.14; runtime yang diuji lokal adalah 3.14.0.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe worker.py
```

Ketik IPv4 LAN Master sekali (atau IP:port jika bukan port 9000). Ambil IP yang
ditampilkan Master, bukan localhost/127.0.0.1 atau 0.0.0.0. Hostname otomatis;
kapasitas default 2 proses. Jangan salin virtual environment dari laptop lain.
Jika perintah py tidak ada, gunakan interpreter Python instalasi Anda.

Master harus memakai versi 3 yang sama dan dijalankan sekali dengan master.py.
Biarkan Worker hidup: pilihan peserta, jumlah proses aktual, slowdown, crash,
dan hang dikirim Master setiap sesi. Untuk kapasitas lebih besar/noninteraktif:

```powershell
$MasterIP = Read-Host 'IPv4 LAN Master'
.\.venv\Scripts\python.exe worker.py --managed --master "${MasterIP}:9000" --procs 4
```

Konfigurasi proses Master tidak boleh melampaui kapasitas yang diiklankan Worker.
STANDBY berarti tidak ikut sesi; CONNECTED terdaftar/menunggu task; PROCESSING
memegang task; COMPLETED sesi berakhir; FAILED proses sesi gagal; DISCONNECTED
koneksi putus. COMPLETED bukan jaminan semua halaman sukses, lihat hasil Master.

Supervisor tetap hidup. Proses sesi mempunyai TCP/heartbeat/Pool sendiri. Crash
mengakhiri proses sesi, hang menghentikan heartbeat sesi; supervisor tidak
mengirim heartbeat pengganti. Task dipulihkan Master, kemudian setelah sesi
selesai supervisor membersihkan child dan kembali standby. Simulasi ini tidak
mematikan laptop fisik. Tidak ada rejoin ke sesi gagal yang sama.

Reconnect jaringan normal memakai jeda 3–5 detik. Registry heartbeat tetap aktif
saat menu Master menunggu input; Worker standby tidak masuk metrik crawling.
Ctrl+C membersihkan proses sesi/Pool milik Worker ini lalu keluar. Menu 0 Master
mengirim shutdown. Jangan menghentikan semua proses Python dengan pkill/taskkill.

Diagnosis dari Worker:

```powershell
$MasterIP = Read-Host 'IPv4 LAN Master'
Test-NetConnection $MasterIP -Port 9000
Test-NetConnection $MasterIP -Port 8000
```

Periksa IP DHCP, AP/client isolation, izin Windows Firewall profil praktikum,
versi paket, dan venv. Program tidak mengubah firewall/jaringan. Jangan matikan
firewall seluruhnya. Worker hanya membuat koneksi keluar, tidak membuka listener.

Isi paket minimal: worker.py, worker_supervisor.py, common.py, crawler_core.py,
requirements.txt, README.md ini. Dependensi pihak ketiga hanya psutil. Semua
argparse, multiprocessing, os, queue, random, signal, socket, threading, time,
uuid, json, hashlib, urllib, collections, html.parser merupakan standard library.
Tidak memerlukan Master, testsite, matplotlib, hasil, cache atau log lama.

Mode legacy dengan --master ... [--persistent] tetap ada untuk Master legacy
--seed ... --expected-workers. Jangan campur mode legacy dengan menu managed v3.


## Source lintas platform terbaru

Source workspace setelah penambahan Termux juga memerlukan worker_platform.py.
Saat memperbarui manual Windows, salin helper itu bersama worker.py dan
worker_supervisor.py; common.py/crawler_core.py tetap diperlukan. psutil tetap
direkomendasikan untuk pengukuran; akses sensor yang ditolak menjadi null dan
tidak menghentikan heartbeat. Windows tetap memakai context default sebelumnya.
ZIP Windows24 November tetap tidak diubah; source baru tidak dimasukkan ke arsip lama.
