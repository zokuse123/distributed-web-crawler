# Worker v3 pada Android Redmi Pad 2 — Termux tanpa root

Status: source disiapkan lintas platform dan diuji regresi pada Windows. Belum
ada hasil dari tablet Anda. Jangan menyebut Android berhasil sebelum smoke dan
sesi nyata dengan Master Windows selesai. Master tetap di Windows.

## 1. Pasang Termux dari sumber resmi

1. Pada tablet, buka dokumentasi instalasi resmi:
   https://github.com/termux/termux-app#installation
2. Untuk panduan ini gunakan jalur F-Droid yang ditautkan proyek Termux:
   https://f-droid.org/en/packages/com.termux/
   Pilih Download APK untuk Termux. Alternatif: rilis resmi
   https://github.com/termux/termux-app/releases (pilih APK sesuai ABI/universal).
   Jangan mengunduh APK repack dari situs acak.
3. Buka APK. Bila Android meminta izin memasang aplikasi dari browser/file manager,
   izinkan untuk sumber yang dipakai setelah memeriksa asal unduhan. Pasang dan
   buka Termux; tunggu instalasi lingkungan awal selesai. Tidak perlu root.
4. Jangan mencampur Termux/pluginnya dari sumber berbeda karena signature berbeda.
   Jika sudah memiliki Termux, jangan uninstall sembarangan (data internal dapat
   hilang); backup dan ikuti panduan resmi jika hendak pindah sumber.
5. Termux:API, Ubuntu/proot, Docker dan compiler tidak diperlukan untuk Worker ini.
   Panduan ini tidak memerlukan instalasi plugin atau mengubah keamanan OS.

## 2. Pindahkan ZIP dari Windows ke Download tablet

File yang dipakai adalah worker_android_termux_v3.zip pada folder packages proyek.
Cara termudah: sambungkan kabel USB data, buka tablet, pilih File transfer/MTP,
lalu dari File Explorer Windows salin ZIP ke Internal storage/Download tablet.
Alternatif: Quick Share atau Bluetooth, lalu pastikan file benar-benar berada di
Download dan namanya tepat worker_android_termux_v3.zip, bukan duplikat (1).zip.
Tidak perlu mengekstraknya lewat file manager Android.

## 3. Perbarui Termux dan beri izin Download

Di Termux gunakan pkg update lalu pkg upgrade. Python harus berasal dari repository
Termux, bukan binary Windows/Linux glibc yang disalin. Modul multiprocessing pada
Python Termux mempunyai patch khusus semaphore/shared memory; Linux biasa bukan
jaminan bahwa build Android tertentu bekerja.

python-psutil sudah diverifikasi pada 25 November 2026 di indeks resmi aarch64:
versi 7.2.2-2, Depends: python, python-pip. Resep build resmi juga tersedia.
Ini membuktikan paket tersedia, bukan membuktikan /proc tablet dapat dibaca.
Anda dapat memeriksa kembali dengan `pkg search python-psutil` atau
`apt-cache policy python-psutil`. Jika paket tidak ditemukan, perbaiki/update
mirror dengan petunjuk resmi (termux-change-repo), lalu ulangi; jangan memakai
repository tidak dikenal atau menonaktifkan verifikasi signature.

Paket APK akan memilih lingkungan yang sesuai perangkat. Periksa `uname -m` dan
output smoke: jika aarch64 dan Python64-bit, lingkungan adalah ARM64. Jangan
menyimpulkan ABI hanya dari nama Redmi Pad2; kirim hasil aktual jika berbeda.

## 4. Blok instalasi (salin sekaligus)

Prasyarat: Termux sudah terpasang dan ZIP sudah ada di Download. Salin blok ini
ke Termux. Saat dialog akses file muncul, pilih Izinkan, lalu kembali ke Termux
dan tekan Enter ketika diminta. Perintah dirangkai && agar tidak lanjut diam-diam
jika tahap sebelumnya gagal. Folder baru selalu dibuat, tanpa menimpa instalasi.

```bash
pkg update &&
pkg upgrade -y &&
pkg install -y python unzip python-psutil &&
termux-setup-storage &&
printf '\nIzinkan akses file pada dialog Android, lalu kembali ke Termux.\n' &&
read -r -p 'Tekan Enter setelah izin diberikan: ' DWC_STORAGE_READY &&
test -r "$HOME/storage/downloads/worker_android_termux_v3.zip" &&
DWC_ANDROID_DIR="$(mktemp -d "$HOME/dwc-termux-v3.XXXXXX")" &&
unzip "$HOME/storage/downloads/worker_android_termux_v3.zip" -d "$DWC_ANDROID_DIR" &&
cd "$DWC_ANDROID_DIR" &&
printf '\nFolder Worker Anda: %s\n' "$PWD" &&
python -c "import worker, worker_supervisor, worker_platform, common, crawler_core; print('Import Worker OK')" &&
python smoke_android.py
```

Jika blok berhenti tanpa menemukan ZIP, periksa:
`ls "$HOME/storage/downloads"`. Gunakan nama file yang tepat. Jika Permission
Denied, periksa izin Termux pada Pengaturan Android lalu ulangi akses storage.
Jika storage sudah pernah disiapkan, termux-setup-storage mungkin meminta
konfirmasi membangun ulang symlink storage; baca prompt sebelum menyetujui.
Perintah ini tidak menghapus isi Download, tetapi jangan mengisinya dengan
file pribadi di struktur symlink Termux itu sendiri.

File dijalankan di $HOME Termux, bukan di /sdcard/Download. Shared storage tidak
memiliki semantik/izin eksekusi POSIX yang sama; cukup jadikan tempat transfer ZIP.
Catat nama folder yang dicetak untuk kembali dengan `cd "$HOME/nama-folder"`.

requirements.txt dalam ZIP hanya menyebut psutil; tidak ada matplotlib. Untuk
Termux, `pkg install python-psutil` adalah jalur yang digunakan, sehingga tidak
perlu `pip install -r requirements.txt` atau pip upgrade. Tidak perlu venv pada
Termux untuk panduan ini. Venv biasa akan menyembunyikan paket yang dipasang pkg;
bila sengaja memakai venv, pahami --system-site-packages terlebih dahulu.
Root requirements.txt proyek adalah dependensi Master dan JANGAN dipakai untuk
instalasi Android. Windows tetap menggunakan venv seperti panduan Windows.

## 5. Memahami smoke test

`python smoke_android.py` menjalankan uji lokal terkontrol pada tablet:
- Mencetak Python, platform, ABI, ukuran pointer dan deteksi Android.
- Mengimpor modul Worker dan mencoba import psutil secara terpisah.
- Mengukur CPU/memori secara independen; yang ditolak menjadi null.
- Membuat Queue/Event serta Pool dengan dua PID proses berbeda.
- Membuka stub TCP + HTTP lokal dan menjalankan Worker subprocess sebenarnya.
- Memverifikasi registrasi, heartbeat registry dan heartbeat sesi, fetch satu
  halaman, penyelesaian sesi, kembali standby, lalu shutdown proses uji sendiri.
- Menyimpan result.json dan worker.log di smoke_results_TIMESTAMP_ID/.

Ini stub protokol lokal, BUKAN Master Windows dan bukan bukti koneksi Wi-Fi.
`passed:true` dapat disertai metrik null jika akses /proc memang ditolak; fitur
networking/crawling tetap dapat lulus. Sampel pertama CPU tidak dilaporkan sebagai
0% pengukuran. Jika multiprocessing gagal pada semaphore/SemLock/_multiprocessing,
jalankan pkg update/upgrade dan kirim error/build Python; jangan mengganti Pool
dengan thread atau satu proses, meminta root, atau mem-patch keamanan Android.
Jika proses berhenti dengan signal9, itu bukan Ctrl+C bersih; lihat bagian baterai.

## 6. Hubungkan dengan Master Windows

1. Laptop menjalankan Master v3 seperti biasa; pilih IP LAN adapter Wi-Fi/hotspot
   yang ditampilkan Master. Website8000 dan TCP9000 sudah harus aktif.
2. Tablet terhubung ke jaringan yang sama. Jika tablet adalah pemberi hotspot,
   gunakan IP laptop Master pada jaringan hotspot itu, bukan IP tablet sendiri.
   Jangan menebak IP lama atau memakai localhost untuk laptop lain.
3. Uji dari folder Worker (tidak memerlukan netcat):

```bash
read -r -p 'IPv4 LAN Master (atau IP:port9000): ' DWC_MASTER
python smoke_android.py --master "$DWC_MASTER"
```

Opsi itu mengulangi uji lokal lalu menambahkan koneksi TCP ke port Master9000 dan
HTTP8000, serta GET /page/0 melalui IP laptop. Gunakan --http-port N jika port
website berbeda. Hasil TCP saja belum membuktikan sesi crawling Windows; lanjutkan
langkah berikut. Koneksi probe9000 singkat tanpa registrasi dapat terlihat sebagai
koneksi ditutup pada log Master; tidak dihitung sebagai peserta.

Jika koneksi gagal, periksa IP/subnet, client/AP isolation, firewall Python pada
Windows, dan apakah website/listener Master hidup. Worker Android tidak perlu
membuka listener jaringan. Jangan menonaktifkan firewall/SELinux atau meminta root.

## 7. Jalankan Worker sekali

```bash
python worker.py
```

Ketik alamat IP Master sekali. Port default9000. Hostname otomatis dapat bernama
localhost/android pada beberapa Android; ID instance tetap unik, lihat juga IP
pada registry. Jika perlu label yang lebih jelas untuk pencatatan:

```bash
python worker.py --managed --master "$DWC_MASTER" --name RedmiPad2 --procs 2
```

Default tetap dua proses. Tidak ada exe/path Windows. Biarkan terminal terbuka.
STANDBY berarti tidak ikut sesi; CONNECTED terdaftar/menunggu; PROCESSING menerima
task; COMPLETED sesi selesai; DISCONNECTED sedang retry; FAILED sesi gagal.
Reconnect biasa berjarak3–5 detik. Slowdown/crash/hang tetap dikirim Master.
Crash mematikan proses sesi, bukan supervisor/tablet; hang menghentikan heartbeat
sesi, bukan heartbeat registry. Target gagal tidak masuk ulang ke sesi yang sama.
Setelah Master mengakhiri sesi, supervisor membersihkan child dan kembali standby.

Minta operator Master: menu1 periksa tablet dan umur HB yang terus diperbarui;
menu4 jalankan satu Worker yang pesertanya memang tablet, cek halaman OK/gagal;
menu1 cek standby kembali. Pemilihan Master v3 deterministik menurut hostname/ID;
jika tablet bukan peserta pada N=1, sementara jalankan hanya tablet sebelum
menguji campuran, atau gunakan label yang konsisten dan verifikasi daftar peserta.
Kemudian jalankan sesi campuran Windows+Android, slowdown dan fault melalui menu.
Jangan menjalankan dua Worker di tablet untuk mengaku dua node fisik.

## 8. Baterai, foreground, dan penghentian

- Biarkan Termux di foreground, jangan swipe-away/force-stop saat benchmark.
- Pada Pengaturan Android/HyperOS cari Aplikasi > Termux > Baterai, lalu pilih
  izin background/tanpa pembatasan yang tersedia secara normal. Nama menu bervariasi;
  lakukan manual jika Anda memilihnya, bukan lewat skrip atau ADB.
- Opsional selama pengujian: `termux-wake-lock`. Setelah selesai:
  `termux-wake-unlock`. Ini membantu CPU tetap bangun, tetapi bukan jaminan OS
  tidak menghentikan proses. Tidak memerlukan Termux:API.
- Android12+ dapat membatasi child/phantom process serta CPU berlebih; sumber
  resmi Termux memperingatkannya. Supervisor+proses sesi+Pool2+helper juga dihitung
  bersama proses aplikasi lain. Jangan menambah proses berlebihan; jangan
  menonaktifkan mekanisme keamanan OS untuk melewati batas tersebut.
- Pantau panas tablet, daya dan Wi-Fi. Thermal throttling dapat mengubah performa.
- Hentikan dengan Ctrl+C (tombol CTRL pada extra keys Termux lalu C). Master menu0
  juga mengirim shutdown. Jangan memakai killall python, karena dapat mengenai
  proses lain. Jika OS melakukan SIGKILL/signal9, cleanup tidak bisa dijamin.

## 9. Checklist yang dikirim setelah pengujian

[ ] uname -m dan Python/bits sesuai lingkungan yang dipakai.
[ ] Smoke imports dan Pool dua PID lulus.
[ ] CPU/memori berupa angka aktual atau null dengan alasan, bukan data palsu.
[ ] registry_hb dan session_hb >0; fetch200; standby_again true.
[ ] TCP9000/8000 dan GET website Master lulus.
[ ] Worker tablet muncul pada menu1 dengan IP/ID sebenarnya, heartbeat bertambah.
[ ] Sesi nyata Master memproses300 halaman, gagal0 dan tablet kembali standby.
[ ] Sesi campuran Windows+Android dan pergantian jumlah peserta lulus.
[ ] Slowdown, crash/hang sesi, requeue/recovery serta standby setelah fault lulus.
[ ] Ctrl+C/shutdown bersih; tidak ada signal9 atau error resource yang diabaikan.

Kirim result.json, worker.log, output awal Worker, serta JSON sesi dari Master.
Tanpa bukti itu, status Android tetap belum tervalidasi. Jangan mengirim data
pribadi di Download. Jika ada metrik unavailable, hasil rata-rata cluster Master
hanya mencakup peserta dengan sampel valid: jelaskan cakupannya pada laporan.
Tablet+Windows adalah node heterogen, bukan sembilan laptop identik; catat model,
arsitektur, OS, jumlah proses, kondisi termal/daya, dan peserta tiap eksperimen.

## Referensi resmi (diperiksa 25 November 2026)

- Instalasi/signature dan batas proses Android: https://github.com/termux/termux-app#installation
- F-Droid yang ditautkan resmi: https://f-droid.org/en/packages/com.termux/
- Resep python-psutil: https://github.com/termux/termux-packages/blob/master/packages/python-psutil/build.sh
- Indeks binary aarch64: https://packages.termux.dev/apt/termux-main/dists/stable/main/binary-aarch64/Packages.gz
- Patch multiprocessing: https://github.com/termux/termux-packages/blob/master/packages/python/0005-impl-multiprocessing.patch
- Lingkungan Termux bukan Linux biasa: https://github.com/termux/termux-packages/wiki/Termux-execution-environment
- Izin/symlink storage: https://github.com/termux/termux-tools/blob/master/scripts/termux-setup-storage.in
- Pelaporan /proc/stat ditolak: https://github.com/termux/termux-packages/issues/11867

- Wake lock tanpa plugin API: https://github.com/termux/termux-tools/blob/master/scripts/termux-wake-lock.in
