# User Guide TT Charging Station

## 1. Gambaran Umum Alur TT Charging Station

Modul `idp_charging_station` digunakan untuk menangani Trouble Ticket (TT) Charging Station yang terhubung dengan sistem VOMS.

Alur utamanya adalah sebagai berikut:

1. VOMS mengirim data ticket ke sistem Odoo melalui API.
2. Sistem Odoo otomatis membuat TT baru di menu `TT Charging Station`.
3. Admin atau Cluster Manager memeriksa ticket yang masuk, lalu assign engineer.
4. Engineer menerima ticket yang sudah di-assign.
5. Engineer melakukan pengecekan lapangan, mengisi bagian `Handling & Repair`, lalu submit hasil pekerjaan ke admin.
6. Saat engineer menerima ticket dan saat submit ticket, sistem menangkap lokasi engineer.
7. Admin memeriksa hasil kerja engineer.
8. Jika hasilnya sudah benar, admin mengubah ticket menjadi `Completed`.
9. Setelah status berubah, sistem mengirim update ticket ke VOMS.
10. Tim VOMS dapat melakukan evaluasi dan menutup ticket di sisi VOMS.
11. Saat VOMS menutup ticket, status ticket di Odoo ikut diperbarui menjadi `Closed`.

Catatan:

- Berdasarkan kode yang ada saat ini, engineer memiliki tombol `Accept` dan `Submit to Admin`.
- Tidak ditemukan tombol `Reject` khusus untuk engineer pada form engineer.
- Jika engineer tidak bisa menangani ticket, proses koordinasi dilakukan ke admin atau cluster manager untuk tindak lanjut.

## 2. Status Ticket yang Perlu Dipahami

Status utama pada ticket adalah:

- `New`: ticket baru masuk dari VOMS dan belum di-assign.
- `Assigned`: ticket sudah di-assign ke engineer.
- `Accepted`: engineer sudah menerima ticket.
- `Repairing`: engineer sudah submit hasil handling ke admin dan ticket menunggu review admin.
- `Completed`: admin sudah menyatakan pekerjaan selesai.
- `Closed`: VOMS sudah menutup ticket dan status di Odoo ikut tertutup.
- `Cancelled`: ticket dibatalkan.

## 3. Panduan Per User

## 3.1 Panduan Cluster Manager

Cluster Manager fokus pada pengecekan ticket baru dan penugasan engineer.

Langkah kerja:

1. Buka menu `TT Charging Station > Trouble Tickets`.
2. Cari ticket dengan status `New`.
3. Buka detail ticket.
4. Periksa data penting seperti:
   - nomor ticket internal,
   - nomor ticket VOMS,
   - station,
   - activity type,
   - cluster,
   - severity,
   - occurrence time,
   - SLA deadline.
5. Pastikan engineer yang akan menangani ticket sudah dipilih pada field `Engineer`.
6. Setelah engineer dipilih, klik tombol `Assign`.
7. Setelah di-assign, status ticket berubah menjadi `Assigned`.
8. Engineer akan menerima notifikasi bahwa ada ticket baru yang harus dikerjakan.

Hal yang perlu diperhatikan:

- Cluster Manager sebaiknya memprioritaskan ticket berdasarkan severity dan SLA.
- Ticket `New` harus segera ditugaskan agar tidak terlambat ditangani.

## 3.2 Panduan Admin

Admin memiliki peran utama untuk monitoring ticket, final checking, menyelesaikan ticket, dan memastikan update terkirim ke VOMS.

### A. Menerima ticket baru dari VOMS

1. Buka menu `TT Charging Station > Trouble Tickets`.
2. Cek ticket baru yang masuk dari VOMS.
3. Pastikan data ticket sudah terbentuk dengan benar, misalnya:
   - nomor ticket VOMS,
   - station,
   - cluster,
   - activity type,
   - customer name,
   - address,
   - phone number,
   - error code dan error name.

### B. Assign ticket ke engineer

1. Jika ticket masih status `New`, pilih engineer yang sesuai.
2. Klik tombol `Assign`.
3. Status ticket menjadi `Assigned`.

### C. Review hasil kerja engineer

1. Setelah engineer menyelesaikan pekerjaannya, ticket akan masuk ke status `Repairing`.
2. Buka ticket tersebut.
3. Periksa bagian `Handling & Repair`, terutama:
   - `Handling Type`,
   - `Repair Category`,
   - `Evidence Photos`,
   - `Error Lines`,
   - `Handling Actions`,
   - `Error Description`,
   - `Repair Description`,
   - `Operator Staff Comments`,
   - `Parts Used`,
   - `Parts Returned`.
4. Periksa juga lokasi engineer pada bagian:
   - `Accept Ticket Location`,
   - `Submit Ticket Location`.
5. Jika perlu, buka map melalui tombol:
   - `Open Accept Map`,
   - `Open Submit Map`.

### D. Menyelesaikan ticket

1. Jika hasil pekerjaan engineer sudah sesuai, klik tombol `Complete`.
2. Status ticket akan berubah menjadi `Completed`.
3. Sistem akan menyimpan `completed_date`.

### E. Push update ke VOMS

1. Admin dapat memastikan update dikirim ke VOMS melalui tombol `Push Update to VOMS`.
2. Cek tab `VOMS Sync` untuk melihat:
   - `voms_sync_done`,
   - `voms_sync_date`,
   - `voms_sync_response`.
3. Setelah VOMS memproses hasil pekerjaan, VOMS dapat mengirim evaluasi balik ke Odoo.
4. Jika VOMS menutup ticket, status di Odoo akan berubah menjadi `Closed`.

## 3.3 Panduan Engineer

Engineer fokus pada penerimaan ticket, pelaksanaan pekerjaan lapangan, pengisian hasil kerja, dan submit ke admin.

Langkah kerja:

1. Buka menu `Engineer's TT > Trouble Tickets`.
2. Cari ticket dengan status `Assigned`.
3. Buka detail ticket.
4. Periksa informasi awal ticket seperti:
   - station,
   - severity,
   - alamat,
   - error code,
   - error name,
   - catatan teknisi,
   - SLA deadline.
5. Klik tombol `Accept`.
6. Saat tombol `Accept` dijalankan, sistem akan menangkap lokasi engineer untuk `accept ticket location`.
7. Setelah accept berhasil, status berubah menjadi `Accepted`.

### Setelah ticket diterima

1. Lakukan pengecekan trouble di lapangan.
2. Isi bagian `Handling & Repair`.
3. Field yang harus diperhatikan antara lain:
   - `Handling Type`,
   - `Repair Category`,
   - upload `Evidence Photos`,
   - `Error Lines`,
   - `Handling Actions`,
   - `Error Description`,
   - `Repair Description`,
   - `Operator Staff Comments`.
4. Jika ada spare part yang dipakai, isi bagian `Parts Used`.
5. Jika ada part yang dikembalikan, isi bagian `Parts Returned`.

### Submit hasil ke admin

1. Setelah semua data handling lengkap, klik tombol `Submit to Admin`.
2. Saat tombol ini dijalankan, sistem akan menangkap lokasi engineer untuk `submit ticket location`.
3. Sistem juga akan memeriksa apakah bagian `Handling & Repair` sudah lengkap.
4. Jika ada field wajib yang belum diisi atau evidence kurang dari 1 file, sistem akan menolak submit.
5. Jika berhasil, status ticket berubah menjadi `Repairing`.
6. Ticket akan masuk ke admin untuk direview.

Catatan engineer:

- Saat ini tidak ada tombol `Reject` khusus untuk engineer pada form yang tersedia di kode.
- Jika ticket tidak bisa ditangani, engineer perlu berkoordinasi dengan admin atau cluster manager.

## 4. Ringkasan Per Role

### Cluster Manager

- Membuka ticket baru.
- Mengecek ticket status `New`.
- Memilih engineer.
- Klik `Assign`.

### Admin

- Mengecek ticket dari VOMS.
- Assign engineer bila perlu.
- Review hasil pekerjaan engineer saat status `Repairing`.
- Klik `Complete`.
- Memastikan update terkirim ke VOMS.
- Memantau sampai status `Closed`.

### Engineer

- Membuka ticket yang statusnya `Assigned`.
- Klik `Accept`.
- Mengerjakan trouble di lapangan.
- Mengisi `Handling & Repair`.
- Upload evidence.
- Klik `Submit to Admin`.

## 5. Penutup

User guide ini dibuat agar user Charging Station dapat memahami alur ticket dari awal sampai akhir dengan sederhana.

Jika nanti sistem ditambah fitur baru seperti tombol reject khusus engineer, dokumen ini perlu diperbarui kembali agar tetap sesuai dengan alur di Odoo.
