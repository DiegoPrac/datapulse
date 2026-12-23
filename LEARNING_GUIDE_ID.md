# Belajar DataPulse dari satu kasus

## Ikuti satu file dari awal sampai grafik

Misalkan kasir mengirim transaksi yang sama dua kali dan satu baris bertanggal 30 Februari. Menjumlahkan file mentah langsung bisa menyesatkan. DataPulse menyimpan sumber, memproses salinan, kemudian menampilkan alasan untuk setiap baris yang dikeluarkan.

1. `src/main.tsx` mengelola formulir akun, pilihan dataset, polling status, tabel dan grafik. `src/api.ts` mendefinisikan tipe respons dan pembungkus fetch. Vite menghasilkan berkas statis yang disajikan FastAPI setelah build. Perubahan filter meminta data baru dari server.
2. `server/main.py` memuat middleware guards untuk memeriksa origin, X-Pulse dan ukuran permintaan tulis. FastAPI memanggil dependensi current untuk memeriksa sesi. Endpoint menerima multipart bernama file melalui `POST /api/datasets`. HTTP 202 dengan id berarti masuk antrean. Hasil belum bisa dibaca saat itu.
3. `server/db.py` membungkus koneksi SQLAlchemy dan transaksi PostgreSQL. `migrations/versions/001.py` membuat tabel. `server/seed.py` mengisi akun lokal jika dipilih. Menyimpan byte asli serta pekerjaan awal dilakukan di transaksi yang sama supaya data tidak tertinggal tanpa pekerjaan.
4. `server/worker.py` mengambil satu pekerjaan queued, mengubahnya menjadi running dan memanggil `server/clean.py`. Setiap 2.000 baris, transaksi menyimpan hasil dan memperbarui kemajuan. Pekerjaan selesai menjadi done atau gagal menjadi failed. Worker aktif dapat menandai pekerjaan macet setelah sepuluh menit tanpa heartbeat. Retry membuat pekerjaan baru dari byte awal.
5. `GET /api/datasets/{id}/report` menunjukkan riwayat percobaan. `GET /api/datasets/{id}/rows?status=clean&page=1` memberi maksimal 20 baris beserta ringkasan, kategori dan tren. Gunakan export=csv atau export=json untuk seluruh hasil yang lolos filter. FastAPI mengalirkan hasil bertahap. CSV diberi pelindung terhadap awalan formula.
6. `server/generate.py` membangkitkan data sintetis. `server/benchmark.py` mengukur waktu setiap tahap dan rencana SQL. Lihat angka serta batas eksperimennya di `docs/BENCHMARK_RESULTS.md`.

## Autentikasi, relasi dan transaksi

Registrasi memakai hash Argon2. Cookie sesi HttpOnly berlaku 12 jam, database menyimpan digest. Tabel accounts terhubung ke sessions dan datasets. Satu dataset memiliki banyak jobs. Satu job menghasilkan banyak entries dengan kunci gabungan job dan seq. Server mengecek owner meski seseorang tahu ID dataset lain. Admin dapat melihat jumlah pekerjaan per status. Menghapus dataset juga menghapus riwayatnya, jadi gunakan data sintetis.

Worker memakai CTE dan `FOR UPDATE SKIP LOCKED`. Bayangkan dua petugas mengambil berkas. Petugas kedua melewati baris yang sedang dikunci petugas pertama. Kunci dilepas setelah status berubah. Penyimpanan per batch membatasi penyangga tulis, namun file asli, teks, array JSON dan set ID tetap membutuhkan memori. Jika batch terakhir gagal, batch sebelumnya mungkin tersimpan. API membatasi akses hasil sampai pekerjaan selesai.

## Praktik pembersihan

Salin header dari docs/ARCHITECTURE.md. Buat empat baris dengan seluruh kolom terisi. Pakai T1 dua kali dengan harga dan jumlah benar, T2 dengan tanggal 2025-02-30, T3 dengan payment_method kosong. Harapkan dua diterima, satu duplikat, satu invalid dan satu sel kosong. Quality = 2/4 = 50%. Completeness = 1 − 1/44 ≈ 97,73%. Nilai kosong yang opsional menjadi Unknown. Kolom penting kosong membuat baris invalid. Jika kemunculan pertama ID rusak, kemunculan valid berikutnya tetap diterima.

Whitespace dirapikan, kategori distandardisasi, kode negara dua huruf diubah ke huruf kapital. Format tanggal ISO atau DD/MM/YYYY menjadi ISO. Decimal menghitung harga × kuantitas secara presisi. Set menyimpan ID valid per pekerjaan, sehingga pencarian rata-rata konstan dan jumlah memori bertambah sesuai ID unik. Skema salah atau ukuran berlebihan dapat menggagalkan seluruh file. Data salah di satu kolom yang bentuknya sah dapat ditandai per baris.

## Baca benchmark dan telusuri kegagalan

Buka `docs/BENCHMARK_RESULTS.md`. Seq Scan membaca hampir seluruh salinan 100.000 baris. Indeks (job, tx) membantu pencarian satu transaksi tertentu. Agregasi bulanan tetap membaca banyak baris, lalu LAG melihat bulan sebelumnya. Indeks menambah ruang dan biaya tulis. Jangan menjumlah waktu per tahap terisolasi dan worker karena pekerjaannya tumpang tindih. Median tiga proses di CI sekitar 5,85 detik. Itu bukan jaminan di laptop.

`tests/test_pipeline.py` memeriksa validasi, dua format, sesi, hak akses dan percobaan ulang. `tests/browser.spec.ts` menjalankan skenario dari pendaftaran hingga ekspor. Jika antrean tidak bergerak, periksa `docker compose logs worker`. Jika 413, cek ukuran dan Content-Length. Jika 415, cek ekstensi. Jika 422, periksa parameter. Jika status failed, cek 11 nama kolom dan encoding UTF-8. Untuk 404 periksa akun pemilik. Perbaiki file sumber yang rusak dan unggah sebagai dataset baru.

## Latihan bertahap

1. Jalankan generator, hitung jumlah baris tanpa header dan cocokkan dengan laporan.
2. Ganti data contoh menjadi 100 baris di salinan lokal dan cek label jumlah.
3. Buat uji spasi berulang dan huruf besar kecil pada kategori.
4. Uji ID yang pertama invalid kemudian valid. Cek urutan klasifikasi.
5. Tambah filter negara dengan bind parameter SQL, lalu sambungkan ke React.
6. Tambahkan ringkasan jumlah sel kosong per kolom tanpa memodifikasi sumber.
7. Tambahkan uji CSV dengan nama produk berawalan tanda sama dengan dan cek hasil aman.
8. Uji dua worker dengan dua file sintetis. Verifikasi setiap job hanya diklaim sekali.
9. Simulasikan heartbeat lama pada database latihan lalu uji retry dan riwayat.
10. Buat migrasi penambahan indeks yang sesuai pola filter negara. Ukur biaya insert.
11. Bandingkan OFFSET dan pagination berbasis urutan seq pada halaman akhir.
12. Tambahkan P95 dan ulangan untuk pengukuran API. Pisahkan waktu jaringan dari TestClient.

## Menjalankan dan merilis

Ikuti README dari folder utama. Salin `.env.example` menjadi `.env`, atur DB_PASSWORD acak dan biarkan APP_ENV=local. Untuk akun demo pilih SEED_DEMO=yes dan isi DEMO_PASSWORD berbeda. Jalankan `docker compose up --build -d`, cek `docker compose ps` lalu buka http://localhost:8000. Dockerfile membangun aplikasi. Compose menyambungkan web, worker dan database melalui jaringan internal. `docker compose down` menghentikan layanan sambil mempertahankan volume. Jika port sibuk, selaraskan pemetaan port dan APP_ORIGIN.

Baca `.github/workflows/check.yml` dari atas. GitHub Actions membuat database pengujian, menjalankan migrasi, seed, lint, pemeriksaan tipe, tes dan build. Job containers menguji Compose secara terpisah. CI memeriksa perubahan kode. Rilis aplikasi ke layanan baru tetap terpisah. Untuk staging, lihat docs/DEPLOYMENT.md, siapkan database terpisah, HTTPS, secret manager, cadangan dan uji pemulihan. Jangan memakai akun demo di produksi.

Untuk setiap latihan, buat cabang baru, tulis hasil yang kamu harapkan, jalankan tes sebelum dan sesudah perubahan lalu jelaskan bedanya dengan kata-katamu sendiri.
