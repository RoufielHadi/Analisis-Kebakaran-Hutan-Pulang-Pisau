# Audit akhir program, situs, dan naskah

Tanggal audit 22 Desember 2026.

## Program dan analisis

- MODIS 2001–2024: 575 dari 576 pasangan aset bulanan (Burn_Date dan QA) tersedia. September 2023 hilang.
- Notebook analisis 24 tahun berjalan untuk grid MODIS asli dan equal-area 250 m.
- Audit dan ringkasan memeriksa tabulasi silang, identitas Dice/IoU dan neraca Hansen.
- Dengan ambang minimum 20 tahun valid bersama, cakupan hanya 510/45.435 sel (1,12%) native dan 2.094/155.466 sel (1,35%) grid 250 m.
- IoU kumulatif F≥1 adalah 0,4941 native dan 0,4370 pada 250 m. IoU F≥2 adalah 0,3750 dan 0,3229. F≥5 tidak mempunyai sel positif bersama.
- September 2023 tidak diganti nilai nol. Tahun 2023 hanya menyumbang 11 bulan MODIS.
- Pemeriksaan sintaks JavaScript dan Python serta validasi JSON lolos. git diff --check lolos.

## Ground truth referensi

Halaman menampilkan 30 titik label Sentinel-2 2019 pada grid 250 m. Di antara titik yang memiliki pengamatan musiman bersama, kategori menunjukkan 17 titik MODIS saja positif (15 referensi terbakar), satu titik positif bersama (referensi terbakar), delapan titik keduanya negatif (empat referensi terbakar), dan empat tanpa pengamatan bersama. Tidak ada titik Landsat saja positif. Titik terpilih ini bukan sampel acak atau kebenaran lapangan, sehingga tidak menghasilkan estimasi akurasi kabupaten.

## Situs

data/time_series.json dan tabel metrik memakai hasil analisis lokal terbaru. index.html menambahkan ringkasan titik Sentinel-2 serta menandai bahwa overlay raster peta masih arsip lama. Halaman tidak menyatakan bahwa overlay spasial sudah mencerminkan analisis baru.

## Naskah dan reviewer

Draf di folder Dokumentasi sudah diperbarui untuk menyebut ukuran kesepakatan, cakupan valid, keterbatasan September 2023 dan batas generalisasi. Catatan reviewer tentang 30 artikel jurnal lima tahun terakhir masih belum terpenuhi. Tabel/gambar naskah dan domain gambut juga masih perlu diverifikasi sebelum naskah dinyatakan siap submit. Audit terperinci tersedia di Dokumentasi/Audit_Revisi_Naskah_dan_Kode.md.

## Deployment dan risiko

Commit terbaru dipush ke revisi/hansen-sentinel-2019. Deployment menggunakan main, yang telah disiapkan lokal sebagai fast-forward. Push main membutuhkan lolos tinjauan izin otomatis. Overlay raster lama belum diganti dengan raster hasil analisis terbaru.

