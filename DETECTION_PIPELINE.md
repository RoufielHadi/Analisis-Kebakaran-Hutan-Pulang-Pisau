# Deteksi dan harmonisasi

## Wilayah dan observasi

Tahun 2001–2024, 1 Juli sampai 30 November (akhir eksklusif 1 Desember). Tanpa geometri pengganti. Toleransi 3% terhadap BPS merupakan pengaman untuk kesalahan besar. Verifikasi visual tetap diperlukan. [JRC GSW v1.4](https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater) max_extent menyingkirkan seluruh riwayat air, termasuk air musiman. Masker ini dapat mengeluarkan daratan yang pernah tergenang.

## Landsat

Koleksi LANDSAT/{LE07,LC08,LC09}/C02/T1_L2. Kanal hijau/NIR/SWIR1/SWIR2 berurutan 2/4/5/7 untuk ETM+ dan 3/5/6/7 untuk OLI. Reflektansi = DN × 0,0000275 − 0,2. QA_PIXEL menolak fill, dilated cloud, cloud, shadow, snow dan cirrus untuk OLI. QA_RADSAT harus nol. Komposit median memakai sensor yang tersedia. Syarat dua pengamatan mengurangi cakupan di area berawan atau celah SLC-off.

R(a,b) = (a−b)/(a+b) dengan penyebut mendekati nol dikeluarkan. NBR = R(NIR,SWIR2), MNDWI = R(hijau,SWIR1). Aturan awal warisan proyek ialah NBR < 0,12, SWIR2 > 0,08 dan MNDWI < 0. Uji satu parameter per skenario N10/N14 dan S06/S10. Ambang belum terkalibrasi. Delta membandingkan median Juli–Agustus dan September–November dengan syarat NBR awal − akhir ≥0,1. Kontras musiman dapat melewatkan kejadian di luar pasangan waktu ini.

## MODIS dan grid

[MCD64A1.061](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD64A1) memakai perubahan reflektansi dan api aktif. QA bit 0–2 harus 1,1,0 (darat, valid, periode penuh). BurnDate harus berada dalam periode sebelum reduksi maksimum. Hitungan hari memakai selisih tanggal aktual termasuk tahun kabisat. Syarat 5 bulan valid untuk M, 12 untuk full. Pindahkan label ke grid 250 m memakai nearest-neighbor bawaan GEE.

Grid pembanding asli mengikuti proyeksi sinusoidal MODIS. Grid kedua EPSG:6933 berukuran 250 m, asal (0,0). Penghitungan Landsat memakai grid 30 m EPSG:6933. Rata-rata berbobot tumpang tindih dihitung sebelum binarisasi tahunan. Pertahankan pusat sel di dalam batas dengan ≥50% luas darat dan ≥80% darat teramati. Fraksi positif dihitung terhadap luas teramati. Sel tepi yang lolos dihitung utuh untuk statistik label. Ukuran sel ekspor tidak menambah detail spasial MODIS.

## Kontrak berkas

Tiap tahun memuat land (fraksi darat), coverage (fraksi sel teramati), obs (rerata pengamatan per daratan), L, N10, N14, S06, S10, delta (fraksi positif), M dan full (biner). Nama diawali tahun dan garis bawah. NoData −9999. Penjumlahan frekuensi dilakukan di Python setelah masker bersama tersedia.
