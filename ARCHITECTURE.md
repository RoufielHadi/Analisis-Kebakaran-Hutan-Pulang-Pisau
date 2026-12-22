# Alur data dan reproduksi

| Komponen | Masukan | Keluaran |
|---|---|---|
| siapkan_gee.py | GeoJSON OSM dan skrip gee/ | data/gee/Pulang_Pisau_GEE.js |
| Earth Engine | Skrip siap tempel, koleksi publik | Drive PP_v5, empat Landsat native tahunan dan enam blok MODIS bulanan |
| modis_pc.py --download | Katalog MCD64A1.061, pasangan bulanan dan enam blok GEE | PP_PC_MODIS, manifest_mcd64.csv dan audit_mcd64.csv |
| ringkasan.py | Hasil dua grid | ringkasan_grid.csv, skenario_grid.csv, hansen_grid.csv dan kesepakatan_tahunan.png |
| gabung_gee.py | Landsat yang sudah ada, tahun native tambahan dan MODIS bulanan | data/gee/merged, audit dan blok 44 band |
| referensi.py --download | COG Sentinel-2 dan Hansen, Zenodo | data/raw, manifest dan pratinjau di output/v2 |
| analisis_raster.py | data/gee, data/raw, batas | output/v2/{native,250} |
| notebooks/ | Modul Python repositori | Tabel, grafik dan peta dari perhitungan yang sama |

Simpan data mentah, ekspor, kredensial dan hasil lokal di luar commit. Saat merekam eksperimen, simpan hash commit, manifest, tanggal ekspor GEE, ID tugas, versi paket dan domain.json. Gunakan folder keluaran baru atau arsipkan hasil sebelumnya sebelum mengulang eksperimen. Pengunduh melewati berkas yang sudah tersedia. Bila pemeriksaan gagal, pindahkan berkas bermasalah sebelum mengunduh ulang.

Web GIS pada index.html memakai aset statis historis. Data tersebut tidak dibaca oleh analisis revisi. Penyegaran peta web memerlukan ekspor baru dan pemeriksaan registrasi overlay.
