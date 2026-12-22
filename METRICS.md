# Kesepakatan dan kehilangan tutupan pohon

Gunakan tahun dengan kedua label valid. NoData dikeluarkan. F merupakan jumlah tahun positif, maksimum satu per tahun. Batas dasar 20 tahun bersama dari 24, sensitivitas 16 dan 24. Laporkan ukuran domain setiap kali membandingkan hasil.

- annual.csv memuat tabulasi per tahun. Kode 0 kedua label negatif, 1 hanya Landsat, 2 hanya MODIS, 3 positif bersama. Kode 255 pada tabel referensi menyatakan tidak tercakup atau tidak valid.
- IoU = n3/(n1+n2+n3). Dice = 2 IoU/(1+IoU). Bila gabungan kosong kedua nilai tidak terdefinisi. Keduanya mengukur kesepakatan.
- sensitivity.csv mengulang tabulasi pada F ≥ 1, 2, 5 dengan fraksi Landsat 0,25/0,50/0,75. L_M_0.5 adalah skenario utama. Lfull dan deltaM memiliki kontrol pada observasi bersama yang identik. Perbedaan antarskenario tidak membuktikan efek kausal sensor.
- domain.json memisahkan lokasi yang pernah positif bersama dalam satu tahun dan yang hanya beririsan lintas tahun. coverage.csv mencatat distribusi pengamatan. classes.csv memuat luas sel kelas 0, 1, 2–4, 5–8 dan ≥9. Angka luas label tidak sama dengan luas subpiksel terbakar.
- hansen.csv memakai 2001–2023, minimal 20 tahun bersama. Zona F ≥ 2 dihitung per produk, irisan, gabungan dan luar gabungan. Pindahkan zona ke pusat piksel Hansen. Hitung luas geodesik WGS84 pada datamask = 1 dan treecover2000 ≥30%. Syarat tutupan awal operasional ini membatasi populasi analisis. Untuk setiap zona, loss_ha adalah luas kehilangan tahunan, share adalah bagian kehilangan seluruh periode yang berada di zona dan rate adalah bagian luas zona yang hilang. Jangan menjumlahkan share atau rate antarbaris. Tumpang tindih tidak menetapkan penyebab atau urutan kejadian.
- reference_sites_2019.csv menghubungkan titik tahunan ke sel produk. sentinel_2019.csv menghubungkan perubahan NBR pada dua lokasi ke kategori peta. Laporkan jumlah sampel tiap kategori. Sampel lokal kecil dengan perbedaan musim dan skala tidak mendukung klaim akurasi kabupaten.
