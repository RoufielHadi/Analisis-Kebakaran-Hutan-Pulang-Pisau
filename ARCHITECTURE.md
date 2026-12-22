# Alur data dan reproduksi

| Komponen | Masukan | Keluaran |
|---|---|---|
| siapkan_gee.py | GeoJSON OSM dan skrip gee/ | data/gee/Pulang_Pisau_GEE.js |
| Earth Engine | Skrip siap tempel, koleksi publik | Google Drive PP_v4, satu MODIS dan dua Landsat untuk melanjutkan 2001–2020 |
| gabung_gee.py | Sepuluh GeoTIFF lama dan tiga ekspor tambahan | data/gee/merged, audit dan blok 44 band |
| referensi.py --download | COG Sentinel-2 dan Hansen, Zenodo | data/raw, manifest dan pratinjau di output/v2 |
| analisis_raster.py | data/gee, data/raw, batas | output/v2/{native,250} |
| notebooks/ | Modul Python repositori | Tabel, grafik dan peta dari perhitungan yang sama |

Simpan data mentah, ekspor, kredensial dan hasil lokal di luar commit. Saat merekam eksperimen, simpan hash commit, manifest, tanggal ekspor GEE, ID tugas, versi paket dan domain.json. Gunakan folder keluaran baru atau arsipkan hasil sebelumnya sebelum mengulang eksperimen. Pengunduh melewati berkas yang sudah tersedia. Bila pemeriksaan gagal, pindahkan berkas bermasalah sebelum mengunduh ulang.

Web GIS pada index.html memakai aset statis historis. Data tersebut tidak dibaca oleh analisis revisi. Penyegaran peta web memerlukan ekspor baru dan pemeriksaan registrasi overlay.
