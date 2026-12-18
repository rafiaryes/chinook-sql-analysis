# Contekan Cepat SQL `JOIN` (Referensi Visual — Chinook 4 Tabel)

Halaman ini adalah referensi konsep & sintaks saat kamu mengerjakan `notebooks/01_chinook_sql_joins.ipynb`. Contoh di bawah memakai tabel kecil fiktif (bukan jawaban soal Q1–Q8).

---

## 1. Peta 4 Tabel Inti (ERD)

```text
+--------------------+     +--------------------+     +--------------------+     +--------------------+
|      Customer      |     |      Invoice       |     |    InvoiceLine     |     |       Track        |
|     (59 rows)      |     |    (412 rows)      |     |   (2,240 rows)     |     |   (3,503 rows)     |
+--------------------+     +--------------------+     +--------------------+     +--------------------+
| PK CustomerId      |---< | PK InvoiceId       |---< | PK InvoiceLineId   | >---| PK TrackId         |
|    FirstName       | 1:N | FK CustomerId      | 1:N | FK InvoiceId       | N:1 |    Name            |
|    LastName        |     |    InvoiceDate     |     | FK TrackId         |     |    Composer        |
|    Company         |     |    BillingAddress  |     |    UnitPrice       |     |    Milliseconds    |
|    Address, City,  |     |    BillingCity,    |     |    Quantity        |     |    Bytes           |
|    State, Country, |     |    BillingState,   |     +--------------------+     |    UnitPrice       |
|    PostalCode,     |     |    BillingCountry, |                                |    (AlbumId*,      |
|    Phone, Fax,     |     |  BillingPostalCode |                                |     MediaTypeId*,  |
|    Email           |     |    Total           |                                |     GenreId*)      |
|    (SupportRepId*) |     +--------------------+                                +--------------------+
+--------------------+
```

- **PK (*Primary Key*):** pengenal unik tiap baris (tidak boleh duplikat).
- **FK (*Foreign Key*):** kolom penghubung yang menunjuk ke PK tabel lain.
- **Catatan 4 kolom bertanda `*`:** `Customer.SupportRepId`, `Track.AlbumId`, `Track.MediaTypeId`, dan `Track.GenreId` merujuk ke tabel Chinook lain yang sengaja tidak dimuat di proyek ini. **Abaikan saja** selama latihan.
- **Huruf besar/kecil di DuckDB:** selama tidak dibungkus tanda kutip ganda, `Customer` dan `customer` dianggap sama oleh DuckDB.

---

## 2. Beda `INNER JOIN`, `LEFT JOIN`, dan *Anti-Join*

Bayangkan dua tabel kecil fiktif:

- **Tabel Kiri (`Menu`):** `(1, 'Latte')`, `(2, 'Matcha')`, `(3, 'Mocha')`
- **Tabel Kanan (`OrderItem`):** `(101, menu_id=1)`, `(102, menu_id=1)` *(hanya `Latte` yang laku 2 kali; `Matcha` & `Mocha` belum laku)*

| Jenis `JOIN` | Baris yang Muncul | Kapan Dipakai |
| :--- | :--- | :--- |
| **`INNER JOIN`** | Hanya yang **punya pasangan** di kedua tabel → `Latte (101)`, `Latte (102)` (2 baris) | Saat ingin menganalisis item yang benar-benar terjual / transaksi valid. |
| **`LEFT JOIN`** | **Semua baris tabel kiri**, diisi `NULL` jika kanan tidak ada pasangan → `Latte (101)`, `Latte (102)`, `Matcha (NULL)`, `Mocha (NULL)` (4 baris) | Saat ingin melihat seluruh katalog/pelanggan tanpa menghilangkan yang belum bertransaksi. |
| ***Anti-Join*** (`LEFT JOIN` + `WHERE kanan.id IS NULL`) | Hanya baris kiri yang **tidak punya pasangan** → `Matcha`, `Mocha` (2 baris) | Saat mencari produk yang **belum pernah terjual** atau pelanggan yang **belum pernah order**. |

```sql
-- Pola dasar LEFT JOIN + anti-join
SELECT m.id, m.nama
FROM Menu AS m
LEFT JOIN OrderItem AS o
  ON m.id = o.menu_id
WHERE o.order_id IS NULL;
```

---

## 3. Aturan *Table Alias* (Hindari Error Kolom Ambigu)

Saat menggabung `InvoiceLine` dan `Track`, **keduanya** punya kolom bernama `UnitPrice`. Jika kamu hanya menulis `SELECT UnitPrice`, DuckDB akan error (*Ambiguous reference*).

Gunakan alias singkat yang konsisten:
- `Customer` → `c`
- `Invoice` → `i`
- `InvoiceLine` → `il`
- `Track` → `t`

> **Prinsip bisnis:** Untuk menghitung nilai transaksi historis, selalu gunakan harga saat transaksi terjadi (**`il.UnitPrice`**), bukan harga katalog saat ini (`t.UnitPrice`).

---

## 4. Checklist 3 Langkah Anti-*Fan-Out*

***Fan-out*** terjadi ketika 1 baris di tabel "induk" (mis. 1 `Invoice` bernilai `$10`) digabung dengan 3 baris "anak" di `InvoiceLine` — sehingga angka `$10` **ikut terduplikasi 3 kali** menjadi 3 baris! Jika kamu langsung menjalankan `SUM(i.Total)`, hasilnya membengkak menjadi `$30`.

Sebelum percaya pada hasil `SUM` setelah `JOIN`, selalu cek 3 hal:
1. **Cek `COUNT(*)` sebelum dan sesudah `JOIN`:** apakah jumlah baris melonjak? (Di Chinook, `412` invoice menjadi `2,240` baris setelah digabung `InvoiceLine`.)
2. **Jumlahkan kolom di *granularity* (level baris) paling rinci:** setelah `Invoice JOIN InvoiceLine`, 1 baris = 1 item, jadi jumlahkan `il.UnitPrice * il.Quantity`, **bukan** `i.Total`.
3. **Gunakan `GROUP BY` pada ID + Nama:** jika beberapa item punya `Name` yang sama (di Chinook ada `246` nama `Track` duplikat!), `GROUP BY t.Name` akan menggabungkan item yang berbeda. Selalu tulis `GROUP BY t.TrackId, t.Name`.

---

## 5. Sintaks Modern DuckDB yang Dipakai di Proyek Ini

```sql
-- 1. Mengambil tahun / memotong tanggal ke awal tahun atau bulan
SELECT EXTRACT(YEAR FROM i.InvoiceDate) AS tahun
-- atau: DATE_TRUNC('year', i.InvoiceDate)

-- 2. Membuat kategori kondisi (CASE WHEN)
SELECT CASE
         WHEN o.order_id IS NULL THEN 'Belum Terjual'
         ELSE 'Terjual'
       END AS status

-- 3. CTE (WITH) — memecah query panjang menjadi langkah yang mudah dibaca (contoh tabel fiktif)
WITH ringkasan AS (
    SELECT m.nama, COUNT(o.order_id) AS jumlah_terjual
    FROM Menu AS m
    JOIN OrderItem AS o ON m.id = o.menu_id
    GROUP BY m.nama
)
SELECT * FROM ringkasan ORDER BY jumlah_terjual DESC;

-- 4. Window Function (RANK) — memberi peringkat di dalam tiap grup tanpa menyusutkan baris
SELECT
    grup,
    nama,
    nilai,
    RANK() OVER (PARTITION BY grup ORDER BY nilai DESC) AS peringkat
FROM tabel_ringkasan;
```
