# Analisis Frekuensi Area Terbakar Berulang dan Konsistensi Spasial antara Produk Landsat dan MODIS di Kabupaten Pulang Pisau, Kalimantan Tengah, Periode 2001–2024

**Mata Kuliah:** Pengolahan Citra Digital (PCD) — Semester 5  
**Program Studi:** D4 Teknik Informatika, Jurusan Teknik Komputer dan Informatika  
**Institusi:** Politeknik Negeri Bandung (POLBAN)  
**Tahun Akademik:** 2026/2027  

[![Live Web GIS](https://img.shields.io/badge/Live%20Demo-GitHub%20Pages-blue?style=flat-square)](https://roufielhadi.github.io/Analisis-Kebakaran-Hutan-Pulang-Pisau/)
[![Open In Colab](https://img.shields.io/badge/Open%20In-Google%20Colab-orange?style=flat-square)](https://colab.research.google.com/github/RoufielHadi/Analisis-Kebakaran-Hutan-Pulang-Pisau/blob/main/notebooks/analisis_karhutla_pulang_pisau.ipynb)

---

## Tim Peneliti

| Nama Mahasiswa | NIM | Program Studi | Peran Utama |
| :--- | :--- | :--- | :--- |
| **Roufiel Hadi** | **241524028** | D4 Teknik Informatika | Arsitektur Sistem, Pipeline Pengolahan Raster GEE dan Harmonisasi Spasial |
| **Amalia Khoerina** | **241524003** | D4 Teknik Informatika | Evaluasi Metrik Konsistensi Spasial (IoU, Dice), Analisis Deforestasi, dan Web GIS |


## Revisi penelitian

Analisis menggunakan batas administratif [OpenStreetMap, relasi 16179714](https://www.openstreetmap.org/relation/16179714) © OpenStreetMap contributors, ODbL. Tidak ada stratifikasi gambut. Batas lokal seluas 971.458 ha dibandingkan dengan [BPS Kalimantan Tengah tahun 2022](https://kalteng.bps.go.id/id/statistics-table/3/VUZwV01tSlpPVlpsWlRKbmMxcFhhSGhEVjFoUFFUMDkjMw%3D%3D/total-area-and-number-of-islands-by-regency-municipality-in-kalimantan-tengah-province--2022.html?year=2022) sebesar 965.090 ha. Tahun ekstraksi OSM belum tercatat.

**Status analisis.** Atlas tahunan memakai `data/dashboard.json` dan hasil `output/v2`. Arsip `data/time_series.json` dan raster tahap awal tidak digunakan untuk naskah revisi. Dalam paket replikasi tersedia 287 dari 288 bulan MODIS. September 2023 tidak tersedia sehingga perbandingan 2023 tidak diberi skor. Titik interpretasi Sentinel-2 hanya tersedia untuk 2019.

### Replikasi dari paket data

Setelah mengekstrak paket replikasi Pulang Pisau, jalankan perintah berikut **di direktori hasil ekstraksi**. Repositori Git tidak memuat raster besar atau checksum paket.

```sh
python -m pip install -r requirements-tested.txt
python replay_zenodo.py
```

Skrip memeriksa SHA-256, menghitung ulang dua grid dan membandingkan 17 tabel dengan hasil acuan. Empat gambar dibuat ulang dalam `reproduced/jiki/`. Ekspor GEE baru tidak diperlukan untuk jalur ini. Lihat [sumber dan ketentuan penggunaan](SOURCES.md). Langkah berikut digunakan bila ingin memulai dari data penyedia.

### Menjalankan dari direktori repositori

Gunakan Python 3.11–3.13 dalam lingkungan virtual. Perintah berikut mengambil potongan data publik dan menghasilkan skrip GEE lokal berisi batas lengkap.

```sh
python -m pip install -r requirements.txt
python referensi.py --download
python siapkan_gee.py
```

1. Buka [Earth Engine Code Editor](https://code.earthengine.google.com/) dengan proyek yang memiliki akses. Tempel isi data/gee/Pulang_Pisau_GEE.js. Batas sudah tertanam. Periksa garis batas, lokasi dan luas sebelum memulai tugas.
2. Skrip v5 melanjutkan arsip Landsat 2001–2020 dan grid 250 m 2021–2024 yang telah tersedia. Simpan hasil dari Drive PP_v5 ke `data/gee` tanpa mengganti nama. Uji PP_LS1_native_2021 dan PP_RAW_MODIS_2001 terlebih dahulu.
   - Empat file PP_LS1_native_2021 hingga PP_LS1_native_2024 masing-masing memuat sembilan band satu tahun. Ukuran komputasi per potongan 32 piksel. Bila memori masih habis, ubah SHARD menjadi 16 dan jalankan hanya tahun yang gagal melalui NATIVE_YEARS.
   - Enam file PP_RAW_MODIS mulai 2001, 2005, 2009, 2013, 2017 dan 2021 masing-masing memuat 48 pasangan BurnDate dan QA. Jika keenam file sudah ada, gunakan MODIS_STARTS = [].
   - Pembaca Landsat memilih PP_LS 36 band, lalu PP 44 band, lalu empat file tahunan PP_LS1. Untuk memulai dari nol, isi NATIVE_YEARS dan YEARS_250 dengan seluruh tahun 2001–2024 serta gunakan semua blok MODIS.
3. Jalankan `python modis_pc.py --download` untuk mengambil MCD64A1.061 langsung dari [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/modis-64A1-061). Ekspor GEE bulanan tetap diperlukan sebagai pembanding positif dan acuan grid karena tidak memuat nol darat valid. Siapkan keenam blok PP_RAW_MODIS dan jangan gunakan v4 untuk langkah ini. Unduhan menyimpan dua potongan tiap bulan di data/raw/mcd64_pc tanpa token. Untuk memeriksa ulang cache lokal jalankan `python modis_pc.py`. Enam blok PP_PC_MODIS yang lolos pemeriksaan diprioritaskan bersama-sama sehingga data dari sumber berbeda tidak bercampur.
4. Jalankan `python analisis_raster.py` atau gunakan Run All pada [notebook](notebooks/analisis_karhutla_pulang_pisau.ipynb). Audit Sentinel-2 dan Hansen tetap bisa berjalan sebelum ekspor lengkap. Untuk penggabungan saja jalankan `python gabung_gee.py`. Hasil gabungan 44 band per empat tahun dan merge_audit.csv disimpan di `data/gee/merged`. Kolom common menghitung piksel valid bersama sebelum masker pusat sel. Analisis lengkap per grid membutuhkan enam blok dan disimpan di output/v2/native dan output/v2/250. Jalankan ulang setelah menambahkan berkas.
5. Jalankan `python ringkasan.py` untuk memeriksa konsistensi hasil, membuat grafik dan menghasilkan ringkasan kedua grid. Notebook menjalankan langkah yang sama. Jalankan `python analisis_pendukung.py` untuk grafik naskah dan perbandingan jendela waktu.
6. Untuk pemeriksaan eksploratif arsip lokal saja, `python referensi.py --archive` memerlukan dua berkas Dataset/{Landsat,MODIS}_Tahap4_Stack_Biner_2001_2024.tif. Tahap ini opsional.

### Periode sementara 2001–2020

Jika 480 potongan untuk 2001–2020 sudah tersimpan, jalankan `python modis_pc.py --end-year 2020` lalu `python analisis_raster.py --end-year 2020`. Notebook mendeteksi periode berdasarkan cache dan menyimpan tabel, peta serta grafik di `output/v2/sementara_2001_2020`. Batas sementara 16 tahun valid bersama digunakan untuk eksplorasi. Perbandingan dengan 20 tahun tetap tersedia. Perintah `python ringkasan.py --end-year 2020` membuat ulang ringkasannya.

Bila 2001–2020 sudah tersedia, jalankan `python modis_pc.py --download --start-year 2021`. Blok lama tetap diaudit tanpa meminta katalog lama.

Untuk September 2023, gunakan granula asli NASA [MCD64A1.061](https://doi.org/10.5067/MODIS/MCD64A1.061) dengan nama `MCD64A1.A2023244.h29v09.061.*.hdf` dari Earthdata. Simpan di data/raw. Pasang dependensi opsional dengan `python -m pip install pyhdf`, kemudian jalankan `python modis_pc.py --september-hdf data/raw/NAMA_BERKAS.hdf` dengan nama aktual. Importir memeriksa metadata, ukuran tile, tanggal dan QA positif terhadap GEE, serta nol valid. Periksa 288 baris bulanan, 576 baris manifes, tanpa mismatch dan tanpa bulan kosong sebelum memakai hasil akhir. Notebook menghentikan analisis 24 tahun bila bulan tersebut belum terverifikasi.

Mode diagnostik CLI tetap dapat membuat blok parsial. Jika hanya kedua band September 2023 yang hilang, pemrosesan menandai tahun itu sebagai tidak tersedia. Periksa excluded_years di domain.json. Batas akhir Hansen pada analisis zona mengikuti tahun valid terakhir hingga 2023. Jangan gunakan hasil tanpa memeriksa valid dan valid_pct.

### Data pembanding 2019

- [Zenodo 4551243](https://zenodo.org/records/4551243) menyediakan dua ZIP. Gunakan kolom Reference dari Reference_dataset. Berdasarkan [metode penulis](https://essd.copernicus.org/articles/13/5353/2021/), titik mewakili interpretasi tahunan Sentinel-2 ukuran 20 m. Sebanyak 30 dari 1.298 titik berada dalam batas lokal, terdiri dari 22 YES dan 8 NO. Peta kelas Burn pada ZIP kedua dikecualikan dari label acuan. Di dalam kotak batas terdapat 566 dari 3.651 geometri poligon yang tidak valid.
- [Sentinel-2 L2A COG](https://registry.opendata.aws/sentinel-2-l2a-cogs/) tile 49MHT. Empat tanggal di lokasi pusat dan dua di utara. SCL 4/5, NIR B8A dan SWIR2 B12 20 m. B03/B04 10 m dirata-ratakan untuk visualisasi dan pemeriksaan sinyal. Bandingkan 25 Juli dengan 23 Oktober, keluarkan sel tepi dan wajibkan ≥80% pasangan piksel lolos penyaringan. Sampel dipilih dari pola ketidaksepakatan, sehingga tidak mewakili seluruh kabupaten. dNBR > 0,2 hanya indikator eksploratif.
- [Hansen GFC 2023 v1.11](https://storage.googleapis.com/earthenginepartners-hansen/GFC-2023-v1.11/download.html) tile 00N_110E. Gunakan lossyear, treecover2000 dan datamask pada grid asal. Kehilangan tutupan pohon memiliki beberapa kemungkinan penyebab.

Daftar berkas dan hash tersedia di output/v2/manifest.csv. Lihat [metode](DETECTION_PIPELINE.md), [metrik](METRICS.md) dan [alur data](ARCHITECTURE.md).

### Pemeriksaan tambahan sebelum dan sesudah ekspor

Notebook membaca data lokal secara bawaan. Untuk komputer baru, gunakan perintah unduhan di atas. Sebanyak 544 potongan 31 × 31 piksel disimpan dalam `data/raw/s2_sites`. Data dan hasil lokal tidak masuk Git. Analisis menghasilkan berkas berikut di `output/v2`.

| Berkas | Isi |
|---|---|
| sites_manifest.csv, sites_observations.csv | URL, SHA-256, rentang nilai dan mutu pengamatan Sentinel-2 per tanggal |
| sites_2019.csv | ID Zenodo, label asli, pasangan tanggal pertama yang valid dan rentang perubahan NBR |
| hansen_aoi_2001_2023.csv, hansen_sensitivity_aoi.csv | Seri seluruh AOI dan sensitivitas tutupan awal 10%, 30%, 50% |
| {grid}/reference_sites_2019.csv, {grid}/reference_summary.csv | Titik, sel unik, kelas musiman dan MODIS tahunan, termasuk data hilang |
| {grid}/hansen.csv, {grid}/hansen_sensitivity.csv | Luas kehilangan per zona, tahun dan ambang tutupan awal |
| {grid}/sequence_2015_2016.csv | Kehilangan 2016 menurut deteksi musiman 2015 di lokasi sama, tanpa atribusi sebab |

Sampel titik menggunakan ubin 49MGS, 49MHS, 49MHT dan 49MHU. Pilih piksel pusat SCL 4/5 dengan B8A, B11 dan B12 positif. NBR memakai B8A dan B12. Gunakan tanggal valid pertama dari 25 Juli atau 29 Agustus, lalu 23 Oktober atau 7 November 2019. Delapan ID yang dipilih dari perbedaan awal pada ambang 0,10 juga diuji dengan 5 Juli dan 27 November. Rentang seluruh pasangan bersifat eksploratif. Jangan mengubah label tahunan berdasarkan hasil tersebut.

Kategori musiman 0 berarti keduanya negatif, 1 hanya Landsat, 2 hanya MODIS, 3 keduanya positif dan 255 tanpa pengamatan bersama. MODIS tahunan memakai 0, 1 atau 255 secara terpisah. Label titik tidak mewakili satu sel penuh. Untuk Hansen, gunakan ≥20 tahun valid bersama selama 2001–2022 untuk hasil revisi, F ≥ 2 dan datamask = 1. Luas kehilangan dihitung pada grid asli Hansen. Kolom share memakai total kehilangan domain dan rate memakai luas zona yang memenuhi syarat. Keduanya adalah proporsi 0–1.


### Atlas tahunan

Jalankan `python export_dashboard.py` setelah notebook analisis 2001–2024 selesai
untuk memperbarui `data/dashboard.json` dan 24 PNG di `assets/annual/`.
Atlas memakai kelas pada grid 250 m. PNG ditransformasikan ke Web Mercator
dengan tetangga terdekat untuk tampilan Leaflet. Metrik tetap dihitung pada
grid analisis. Titik referensi ditampilkan untuk 2019. Pada 2023, lapisan
Landsat masih tersedia sementara perbandingan bersama dikecualikan.
