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

**Status:** hasil akhir menunggu ekspor baru. Web GIS, data/time_series.json, gambar dan CSV lama dalam output adalah arsip eksperimen terdahulu. Raster lama terpotong di utara, kehilangan kode NoData dan memakai periode tidak sebanding. Jangan gunakan untuk kesimpulan versi ini.

### Menjalankan dari direktori repositori

Gunakan Python 3.11–3.13 dalam lingkungan virtual. Perintah berikut mengambil potongan data publik dan menghasilkan skrip GEE lokal berisi batas lengkap.

```sh
python -m pip install -r requirements.txt
python referensi.py --download
python siapkan_gee.py
```

1. Buka [Earth Engine Code Editor](https://code.earthengine.google.com/) dengan proyek yang memiliki akses. Tempel isi data/gee/Pulang_Pisau_GEE.js. Batas sudah tertanam. Periksa garis batas, lokasi dan luas sebelum memulai tugas.
2. Untuk melanjutkan arsip lama, pertahankan sepuluh file PP_{native,250}_{2001,2005,2009,2013,2017}.tif di `data/gee`. Skrip v4 membuat dua tugas Landsat 2021–2024. Tunggu juga pemeriksaan MODIS di Console sebelum menjalankan tugas. Salin hasil Drive PP_v4 ke folder yang sama dengan nama asli.
   - `PP_MODIS_native_2001_2024.tif` memuat 48 band M dan full pada grid MODIS.
   - `PP_LS_native_2021.tif` dan `PP_LS_250_2021.tif` masing-masing memuat 36 band. Jika dua file 2021 versi 44 band sudah tersedia, atur DO_LANDSAT=false. Jika hanya satu tersedia, jalankan tugas Landsat yang masih kurang. Versi PP_LS diutamakan.
   - Untuk reproduksi dari nol, isi LANDSAT_BLOCKS dengan [2001,2005,2009,2013,2017,2021]. Jika Console melaporkan band tanpa data, periksa ketersediaan bulan dan QA. Jangan mengisi nilai hilang dengan nol.
3. Jalankan `python analisis_raster.py` atau gunakan Run All pada [notebook](notebooks/analisis_karhutla_pulang_pisau.ipynb). Audit Sentinel-2 dan Hansen tetap bisa berjalan sebelum ekspor lengkap. Untuk penggabungan saja jalankan `python gabung_gee.py`. Hasil gabungan 44 band per empat tahun dan merge_audit.csv disimpan di `data/gee/merged`. Kolom common menghitung piksel valid bersama sebelum masker pusat sel. Analisis lengkap per grid membutuhkan enam blok dan disimpan di output/v2/native dan output/v2/250. Jalankan ulang setelah menambahkan berkas.
4. Untuk pemeriksaan eksploratif arsip lokal saja, `python referensi.py --archive` memerlukan dua berkas Dataset/{Landsat,MODIS}_Tahap4_Stack_Biner_2001_2024.tif. Tahap ini opsional.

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

Kategori musiman 0 berarti keduanya negatif, 1 hanya Landsat, 2 hanya MODIS, 3 keduanya positif dan 255 tanpa pengamatan bersama. MODIS tahunan memakai 0, 1 atau 255 secara terpisah. Label titik tidak mewakili satu sel penuh. Untuk Hansen, gunakan ≥20 tahun valid bersama selama 2001–2023, F ≥ 2 dan datamask = 1. Luas kehilangan dihitung pada grid asli Hansen. Kolom share memakai total kehilangan domain dan rate memakai luas zona yang memenuhi syarat. Keduanya adalah proporsi 0–1.
