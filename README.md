# 📰 Project Pipeline Data Engineering: VOI News Lakehouse

Pipeline otomatisasi ingestion dan pemrosesan data berita VOI.id menggunakan **Apache Airflow** dan **PostgreSQL** dengan konsep **Medallion Architecture (Bronze -> Silver -> Gold)**.

---

## 🛠️ Prasyarat (Prerequisites)

Sebelum menjalankan project, pastikan teman-teman sudah menginstal:
1. **[Git](https://git-scm.com/)**
2. **[Docker Desktop](https://www.docker.com/products/docker-desktop/)** (Pastikan sudah terinstal dan statusnya **Running**)
3. **[DBeaver Community](https://dbeaver.io/)** (Opsional, untuk melihat isi tabel database)

---

## 🚀 Panduan Memulai Cepat (Quickstart)

### 1. Clone Repository
```bash
git clone <URL_REPOSITORY_GITHUB_KAMU>
cd project-bigdata
```

### 2. Siapkan File Environment (`.env`)
Salin file `.env.example` menjadi `.env`:
* **Di Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```
* **Di Linux / macOS / Git Bash:**
  ```bash
  cp .env.example .env
  ```

### 3. Nyalakan Seluruh Sistem dengan Docker
Pastikan **Docker Desktop** sudah menyala, lalu jalankan:
```bash
docker compose up -d
```
> 💡 *Catatan: Saat pertama kali dijalankan, sistem akan otomatis mengunduh image Airflow dan PostgreSQL, menginisialisasi database metadata, dan mengeksekusi `init_lakehouse.sql` untuk membuat schema `bronze`, `silver`, dan `gold`.*

---

## 🌐 Akses Layanan

### 1. Apache Airflow Dashboard
* **URL:** [http://localhost:8085](http://localhost:8085)
* **Username:** `admin`
* **Password:** `admin`

Di dashboard ini terdapat 3 DAG yang sudah berjalan otomatis:
1. **`dag_voi_bronze_pipeline`** (`dag1_Collecting.py`): Scrape berita VOI $\rightarrow$ Validasi null & duplikasi $\rightarrow$ Simpan ke tabel `bronze.articles`. Berjalan otomatis setiap **30 menit** (`*/30 * * * *`, menit `:00` & `:30`).
2. **`dag_voi_silver_pipeline`** (`dag2_Processing.py`): Mengambil data Bronze $\rightarrow$ Pembersihan teks, filter tag & redaksi $\rightarrow$ Simpan ke tabel `silver.articles`. Berjalan otomatis setiap **30 menit** (`10,40 * * * *`, 10 menit setelah Bronze).
3. **`dag_voi_gold_warehouse`** (`dag3_Warehouse.py`): Memproses data Silver menjadi Star Schema (`dim_*`, `fact_article`) dan analytics views di schema `gold`. Berjalan otomatis setiap **30 menit** (`15,45 * * * *`, 5 menit setelah Silver).

### 2. Database Lakehouse (DBeaver / pgAdmin)
Hubungkan database client kamu dengan konfigurasi berikut:

| Parameter | Nilai |
| :--- | :--- |
| **Host** | `localhost` |
| **Port** | `5434` |
| **Database** | `project_bigdata_db` |
| **Username** | `postgres` |
| **Password** | `postgrespassword` |

Di dalam database terdapat 3 schema:
* **`bronze`** $\rightarrow$ `articles` (Data mentah asli dari web)
* **`silver`** $\rightarrow$ `articles` (Data bersih, tag tanpa href, redaksi tanpa href, teks tanpa iklan)
* **`gold`** $\rightarrow$ `daily_article_metrics`, `editor_team_productivity`, `v_recent_articles_dashboard` (Siap visualisasi)

---

## 📁 Struktur Direktori
```text
project-bigdata/
├── dags/
│   ├── dag1_Collecting.py      # DAG 1: Scrape & Ingest ke Bronze
│   ├── dag2_Processing.py      # DAG 2: Preprocessing Bronze ke Silver
│   ├── dag3_Warehouse.py       # DAG 3: Load Silver ke Gold Star Schema
│   └── script/
│       ├── main.py             # Crawler scraper VOI
│       ├── validate_raw.py     # Validasi NULL, duplikasi & ekstraksi hash
│       ├── save_raw.py         # Ingestion data mentah ke Bronze DB
│       ├── preprocessing.py    # Transformasi & Ingestion ke Silver DB
│       ├── gold_warehouse.py   # Transformasi & Load ke Gold Warehouse
│       └── db_connection.py    # Helper koneksi database (Docker & Host)
├── db/
│   └── init_lakehouse.sql      # Inisialisasi schema & tabel Medallion
├── docker-compose.yaml         # Orkestrator Airflow & Postgres
├── .env.example                # Template konfigurasi environment
├── .gitignore                  # File/folder yang diabaikan Git
└── README.md                   # Dokumentasi project
```

---

## 🔄 Memperbarui Perubahan File di Docker
## 💡 Tutorial: Menambahkan DAG Gold & Update SQL Tanpa Menghapus Data Existing

Jika kamu berada di kondisi:
* Database PostgreSQL sudah terisi data hasil scraping (**Bronze**) dan data hasil pembersihan (**Silver**).
* Kamu menambahkan file baru:
  * `dags/dag3_Warehouse.py`
  * `dags/script/gold_warehouse.py`
  * Perubahan pada `db/init_lakehouse.sql` (tabel dimensi, fakta, dan view di schema `gold`).
* **Ingin mengaktifkannya di Docker & Airflow tanpa kehilangan data Bronze & Silver yang sudah ada.**

Berikut langkah-langkah yang harus kamu jalankan:

### ⚠️ PERINGATAN PENTING
> [!CAUTION]
> **JANGAN JALANKAN `docker compose down -v`!**
> Perintah dengan bendera `-v` (*volume*) akan **menghapus volume database Docker secara permanen**, sehingga semua data Bronze dan Silver yang sudah kamu kumpulkan akan hilang. Cukup biarkan container tetap berjalan atau gunakan `docker compose restart`.

---

### Langkah 1: Terapkan Skema Baru ke Database (Pilih salah satu)

#### 🔹 Cara A: Otomatis via DAG (Paling Direkomendasikan)
Kamu sebenarnya **tidak perlu menjalankan query SQL apapun secara manual**.
Di dalam `dag3_Warehouse.py`, task kedua adalah `ensure_gold_schema_task` yang memanggil fungsi `ensure_gold_schema()` di `gold_warehouse.py`. Fungsi ini sudah dirancang dengan sintaks `CREATE TABLE IF NOT EXISTS`, sehingga saat DAG 3 pertama kali dijalankan, seluruh tabel dimensi (`dim_category`, `dim_date`, `dim_reporter`, `dim_editor`), tabel fakta (`fact_article`), dan views akan otomatis dibuat tanpa menyentuh data Bronze & Silver.

#### 🔹 Cara B: Manual via Terminal PowerShell
Jika kamu ingin membuat tabel Gold di database terlebih dahulu sebelum Airflow berjalan:
```powershell
Get-Content db/init_lakehouse.sql | docker exec -i postgres-lakehouse psql -U postgres -d project_bigdata_db
```
*(Seluruh query di `init_lakehouse.sql` bersifat idempotent/aman karena menggunakan `CREATE TABLE IF NOT EXISTS`).*

---

### Langkah 2: Refresh Airflow untuk Membaca File Python Baru

Karena folder `./dags` terhubung secara *live* (*bind mount*) ke dalam container Docker, kamu **TIDAK PERLU** menjalankan `docker compose build` ataupun mematikan docker.

Agar Airflow langsung mendeteksi file `dag3_Warehouse.py` dan helper `gold_warehouse.py` tanpa menunggu interval scheduler, jalankan perintah berikut di terminal:

```bash
docker compose restart airflow-dag-processor airflow-scheduler airflow-worker
```

Perintah di atas hanya me-restart proses pembaca DAG dan worker Airflow dalam beberapa detik, **tanpa mematikan database** (`postgres-lakehouse`), sehingga data dan koneksi tetap aman.

---

### Langkah 3: Aktifkan DAG di Webserver Airflow
1. Buka browser dan masuk ke [http://localhost:8085](http://localhost:8085).
2. Temukan DAG baru: **`dag_voi_gold_warehouse`**.
3. Klik tombol toggle switch menjadi **ON** (Unpause).
4. Klik tombol **Trigger DAG** (ikon Play `▶`) jika ingin langsung memproses data Silver yang sudah ada ke schema Gold tanpa menunggu jadwal cron berjalan.
5. Cek tabel di DBeaver pada schema `gold`: `dim_category`, `dim_date`, `dim_reporter`, `dim_editor`, dan `fact_article` kini sudah terisi!

---

## 🔄 Panduan Umum Pembaruan File di Docker

Project ini menggunakan image bawaan (`apache/airflow:3.3.2` dan `postgres:17-alpine`) tanpa custom `Dockerfile`, sehingga **tidak perlu** menjalankan `docker compose build`. Langkah yang perlu dilakukan tergantung jenis file yang diubah atau ditambahkan:

### 1. Perubahan / Penambahan File `.py` (`dags/` atau `dags/script/`)
Folder `./dags` sudah terhubung langsung (*bind mount*) ke `/opt/airflow/dags` di dalam container.
* **Tidak perlu** `docker compose build` maupun `docker compose up -d` ulang.
* Airflow (`airflow-dag-processor`) akan mendeteksi file baru atau perubahan kode secara otomatis dalam beberapa detik.
* Jika ingin perubahan langsung terbaca tanpa menunggu atau ada perubahan pada modul helper di `dags/script/`, jalankan:
  ```bash
  docker compose restart airflow-dag-processor airflow-scheduler airflow-worker
  ```

### 2. Perubahan / Penambahan File `.sql` (`db/init_lakehouse.sql`)
File `db/init_lakehouse.sql` hanya dieksekusi **satu kali** oleh PostgreSQL saat volume database pertama kali dibuat (masih kosong). Menjalankan `docker compose up -d` saja **tidak akan** menjalankan ulang script `.sql` tersebut.
* **Opsi A — Tanpa menghapus data yang sudah ada (Disarankan):**
  Jalankan query SQL tambahan langsung lewat DBeaver, atau eksekusi file `.sql` ke container yang sedang berjalan:
  ```powershell
  Get-Content db/init_lakehouse.sql | docker exec -i postgres-lakehouse psql -U postgres -d project_bigdata_db
  ```
  *(Atau ganti dengan file `.sql` baru/migrasi yang ingin dijalankan).*
* **Opsi B — Reset total database dari awal (Menghapus semua data di volume!):**
  ```bash
  docker compose down -v
  docker compose up -d
  ```

### 3. Perubahan `.env`, `docker-compose.yaml`, atau Library Python (`_PIP_ADDITIONAL_REQUIREMENTS`)
Jika mengubah environment variable, port, atau menambah library di `_PIP_ADDITIONAL_REQUIREMENTS` pada `.env`:
```bash
docker compose up -d
```
Docker Compose akan otomatis membuat ulang (*recreate*) container yang konfigurasinya berubah.

---

## 🛑 Cara Menghentikan Container
Jika selesai bekerja dan ingin menghemat RAM:
```bash
docker compose down
```
*(Data di database tetap aman tersimpan di volume Docker. Gunakan `docker compose down -v` hanya jika ingin menghapus seluruh data volume).*
