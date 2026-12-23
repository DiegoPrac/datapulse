# DataPulse · Latihan wawancara teknis

Gunakan naskah ini sebagai bahan latihan. Coba jelaskan satu contoh di layar, cocokkan dengan kode dan rekam waktumu. Sesuaikan jawaban dengan pekerjaan yang sudah kamu lakukan sendiri.

## Self-introduction

Hi, I’m Diego Valentino Augusta, a third-semester Information Technology student at Universitas Jember in Indonesia. My coursework includes web development, databases and information security. I’m looking for an opportunity to learn through code review and contribute to real software. One example of my independent project work with AI assistance is DataPulse.

## Versi 30 detik

DataPulse checks transaction files before people report sales. A Python worker flags invalid rows and duplicate IDs while preserving the source. A React dashboard explains the results. In three runs of 100,000 synthetic rows, the median processing time was about 5.85 seconds. This independent, AI-assisted project helps me study PostgreSQL and background processing.

## Versi 1 menit

A duplicate transaction can inflate revenue even if every field is present. DataPulse separates valid transactions, duplicates and invalid rows. FastAPI accepts CSV or JSON, stores the original and queues a job in PostgreSQL. A separate Python process normalizes fields, checks amounts and tracks valid transaction IDs across batches. The dashboard shows progress and lets users filter and export results. With 100,000 synthetic rows, 91,745 were accepted on each run. The repository includes SQL plans for a specific index experiment and explains why the timing cannot predict every query. I defined the project goals and used AI to help generate and test the implementation. I am learning to read those plans and reproduce the results independently.

## Versi 3 menit

Suppose a shop exports transactions twice, combines both files and sends them to an analyst. The file might contain duplicate sales, missing payment methods and dates that do not exist. DataPulse addresses a question that comes before the sales chart. Which rows should the analyst actually count?

The user signs in and submits a CSV file or a JSON array. FastAPI creates a dataset with the original bytes and inserts a job in the same PostgreSQL transaction. The API returns an identifier immediately after that commit. Processing continues in a separate Python worker, and the React interface checks the latest status.

The worker uses a locking query to claim one queued job. Other workers can skip that row. The cleaning function trims whitespace, normalizes category names and parses dates. It checks the amount with Decimal arithmetic. It records missing cells before filling optional defaults. Only valid transaction IDs enter the deduplication set. That order matters because a broken first record should not disqualify a corrected record. Results and progress are committed together in batches of two thousand. If a worker fails, a retry reads the original and produces another job history entry.

The reproducible experiment uses a fixed seed and three uploads of one hundred thousand rows. Each produced 91,745 accepted rows, 5,707 invalid rows and 2,548 duplicates. The median worker time was about 5.85 seconds including writes. Another experiment measured a single selective lookup on a temporary table before and after adding an index. The plan changed from a sequential scan to an index scan. A monthly aggregation still benefits from reading a large share of the data. The result of that one lookup cannot tell us how the whole service performs.

I defined DataPulse as a personal learning project. AI assisted with implementation, documentation and automated tests. My next priorities are to repeat the experiment on different data distributions, measure peak memory, and compare pagination strategies. The current worker batches database writes but still holds the file and a set of IDs in memory. That is the first limit I would investigate before accepting significantly larger uploads.

## Kontribusi pribadi dan transparansi

“I defined the problem, target users and constraints for this portfolio project. An AI coding assistant produced substantial parts of the code, tests and documentation. I’m working through the implementation and can distinguish the parts I’ve personally verified from the parts I’m still studying.”

Setelah melakukan modifikasi sendiri, tambahkan contoh spesifik dengan pola “I changed [rule] because [reason]. I verified it with [test] and observed [result].” Ganti bagian dalam kurung dengan bukti yang benar-benar kamu miliki. Jangan mengaku menjalankan tes manual hanya karena CI lulus.

## Saat belum tahu

“I haven’t used that in production. My current understanding is limited to this example. I would check the official documentation, build a small test and compare the result against the requirement. May I walk through how I would test it?”

## Dua puluh pertanyaan

### 1. Why return HTTP 202?

**Arti** — Mengapa mengembalikan HTTP 202?

**Answer** — The API has stored the upload and queued a job. The client must check the job before displaying results.

**Penjelasan** — Permintaan diterima saat pekerjaan belum selesai. Tampilkan status pemrosesan.

**Rujukan** — `server/main.py`

**Follow-up** — How would you handle a client timeout?

### 2. Why use a PostgreSQL queue?

**Arti** — Mengapa memilih antrean PostgreSQL?

**Answer** — An upload and its first job can share a transaction. This keeps the deployment small but puts queue traffic on the database.

**Penjelasan** — Keuntungan utamanya konsistensi. Pantau beban database saat worker bertambah.

**Rujukan** — `server/worker.py`

**Follow-up** — When would a dedicated queue help?

### 3. How do two workers avoid the same job?

**Arti** — Bagaimana dua worker menghindari pekerjaan yang sama?

**Answer** — A locking CTE skips locked rows and updates one selected job to running. The lock ends at commit.

**Penjelasan** — Status berubah ketika klaim selesai. Kunci tidak dipertahankan selama seluruh impor.

**Rujukan** — `server/worker.py`

**Follow-up** — Could a job be delayed indefinitely?

### 4. What happens if a worker stops?

**Arti** — Apa akibat worker berhenti?

**Answer** — An active worker marks stale jobs failed after ten minutes without a heartbeat. A retry creates a new attempt from the original.

**Penjelasan** — Worker lain harus berjalan agar deteksi timeout terjadi. Riwayat lama tetap ada.

**Rujukan** — `server/worker.py`

**Follow-up** — How would you prevent an expired worker from writing?

### 5. Why commit every 2,000 rows?

**Arti** — Mengapa melakukan commit setiap 2.000 baris?

**Answer** — A batch bounds the insert buffer and lets the UI observe progress. This batch size is a design choice that still needs comparison.

**Penjelasan** — Batch kecil menambah frekuensi commit. Batch besar memakai lebih banyak memori.

**Rujukan** — `server/worker.py`

**Follow-up** — How would you benchmark other batch sizes?

### 6. What distinguishes schema errors from row errors?

**Arti** — Apa beda kesalahan skema dan baris?

**Answer** — Unexpected columns invalidate the input structure. A malformed date in an otherwise valid structure gets a row-level reason.

**Penjelasan** — Satu tanggal salah masih bisa dilaporkan tanpa menggagalkan berkas yang strukturnya benar.

**Rujukan** — `server/clean.py`

**Follow-up** — What if the final row is structurally invalid?

### 7. Why use Decimal for money?

**Arti** — Mengapa memakai Decimal untuk uang?

**Answer** — Decimal arithmetic can compare quantity times unit price with the supplied total without binary floating-point rounding artifacts.

**Penjelasan** — Coba tiga barang seharga 0,10. Nilai untuk validasi harus tepat 0,30.

**Rujukan** — `server/clean.py`

**Follow-up** — How would you support several currencies?

### 8. How do you detect duplicates?

**Arti** — Bagaimana mendeteksi duplikat?

**Answer** — A job-wide set tracks valid transaction IDs. The first valid row wins, including when a later batch repeats the ID.

**Penjelasan** — ID invalid tidak masuk set. Pengujian harus melintasi batas batch.

**Rujukan** — `server/clean.py`

**Follow-up** — How would you handle a million unique IDs?

### 9. How are missing values counted?

**Arti** — Bagaimana menghitung nilai kosong?

**Answer** — The parser counts empty cells after trimming and before filling optional fields. Missing required values invalidate the row.

**Penjelasan** — Satu baris bisa memiliki beberapa sel kosong. Jangan menghitung sel sebagai jumlah baris.

**Rujukan** — `server/clean.py`

**Follow-up** — What happens to a blank payment method?

### 10. How do quality and completeness differ?

**Arti** — Apa beda kualitas dan kelengkapan?

**Answer** — Quality measures accepted rows. Completeness measures filled cells across eleven fields. A fully populated duplicate lowers quality alone.

**Penjelasan** — Tunjukkan contoh dua baris identik yang semua kolomnya terisi.

**Rujukan** — `server/main.py`

**Follow-up** — How would you handle zero processed rows?

### 11. How is ownership enforced?

**Arti** — Bagaimana kepemilikan diperiksa?

**Answer** — A dependency resolves the session. An ownership query checks the dataset and account together before exposing any rows.

**Penjelasan** — Tautan ekspor tetap meminta sesi. Hak admin untuk statistik tidak otomatis memberi akses data pengguna.

**Rujukan** — `tests/test_pipeline.py`

**Follow-up** — What should another user see?

### 12. How are spreadsheet exports protected?

**Arti** — Bagaimana ekspor spreadsheet dilindungi?

**Answer** — The CSV path prefixes cells with suspicious formula starters and uses a CSV writer for quoting.

**Penjelasan** — Pengutipan menjaga struktur CSV. Awalan apostrof membantu mencegah eksekusi formula.

**Rujukan** — `server/clean.py`

**Follow-up** — What edge cases would you test in another spreadsheet app?

### 13. Why keep the original upload?

**Arti** — Mengapa menyimpan unggahan asli?

**Answer** — It makes retries reproducible and preserves evidence of what was submitted. Storage and retention then matter.

**Penjelasan** — Byte sumber disimpan sekali per dataset dan hasil berada di job berbeda.

**Rujukan** — `migrations/versions/001.py`

**Follow-up** — How would you implement retention rules?

### 14. How does the dashboard find the latest job?

**Arti** — Bagaimana mencari pekerjaan terbaru?

**Answer** — A lateral join finds the highest job ID for each owned dataset. An index starts with dataset and then orders by ID.

**Penjelasan** — Setiap dataset mendapat satu riwayat terbaru walau pernah dicoba ulang.

**Rujukan** — `server/main.py`

**Follow-up** — What would a window-function alternative look like?

### 15. What did the index experiment measure?

**Arti** — Eksperimen indeks mengukur apa?

**Answer** — One warm lookup on the same temporary data had median execution times of 8.221 and 0.012 milliseconds before and after indexing.

**Penjelasan** — Tujuh pengukuran per kondisi memakai satu kunci transaksi. Biaya membuat indeks tidak dihitung.

**Rujukan** — `docs/BENCHMARK_RESULTS.md`

**Follow-up** — How could cache order bias the result?

### 16. Why can a sequential scan be reasonable?

**Arti** — Kapan pemindaian berurutan masuk akal?

**Answer** — An aggregation over most rows may read fewer pages sequentially than by following many index entries.

**Penjelasan** — Lihat jumlah baris yang lolos dan buffer pada rencana agregasi.

**Rujukan** — `docs/BENCHMARK_RESULTS.md`

**Follow-up** — How would you compare estimated and actual rows?

### 17. What does LAG do here?

**Arti** — Apa kegunaan LAG pada eksperimen ini?

**Answer** — After the CTE groups sales by month, LAG reads the previous available monthly total in date order.

**Penjelasan** — Jika suatu bulan kosong, baris sebelumnya belum tentu bulan kalender sebelumnya.

**Rujukan** — `server/benchmark.py`

**Follow-up** — How would you fill missing months?

### 18. How reproducible is the benchmark?

**Arti** — Seberapa mudah benchmark diulang?

**Answer** — A fixed seed reproduces the input. Hardware, cache state and runner load still affect elapsed time. The API measurement uses TestClient.

**Penjelasan** — Bandingkan hasil klasifikasi lebih dahulu. Uji jaringan nyata perlu eksperimen terpisah.

**Rujukan** — `server/generate.py`

**Follow-up** — Why report the median?

### 19. How does the UI avoid displaying stale results?

**Arti** — Bagaimana UI mencegah hasil lama tampil?

**Answer** — The React effect keeps a validity flag and ignores outdated results after its cleanup runs. Requests can still consume resources.

**Penjelasan** — Saat pengguna mengganti dataset, respons sebelumnya mungkin datang terlambat. Pembatalan request bisa menghemat sumber daya.

**Rujukan** — `src/main.tsx`

**Follow-up** — Would you introduce AbortController?

### 20. What would you change for larger files?

**Arti** — Apa perubahan untuk berkas lebih besar?

**Answer** — I would stream input, move raw objects to private storage and evaluate a staging table with unique keys for deduplication.

**Penjelasan** — Batch insert saja tidak membatasi memori parser JSON dan set ID. Ukur memori puncak sebelum mengubah arsitektur.

**Rujukan** — `docs/ARCHITECTURE.md`

**Follow-up** — How would you preserve first-valid-row semantics?
