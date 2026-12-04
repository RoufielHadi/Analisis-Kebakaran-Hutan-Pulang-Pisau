# Formulasi Matematis, Metrik PCD, dan Perbandingan Landsat vs. MODIS

Dokumen ini memuat formulasi matematis, definisi operasi piksel, metrik evaluasi konsistensi spasial, serta bukti visual dan kuantitatif perbandingan antara sensor **Landsat (30 m $\rightarrow$ 250 m)** dan **MODIS MCD64A1 (500 m $\rightarrow$ 250 m)** pada Tugas Besar Pengolahan Citra Digital (PCD) Kabupaten Pulang Pisau periode **2000–2024**.

---

## 1. Indeks Spektral dan Kriteria Segmentasi Citra

### A. Normalized Burn Ratio (NBR)
Digunakan pada citra reflektansi permukaan Landsat untuk mendeteksi bekas area terbakar (*burn scars*):
$$\text{NBR} = \frac{\rho_{\text{NIR}} - \rho_{\text{SWIR2}}}{\rho_{\text{NIR}} + \rho_{\text{SWIR2}}}$$

* **Landsat 7 ETM+ (`2000–2012`):** $\rho_{\text{NIR}} = \text{SR\_B4}$, $\rho_{\text{SWIR2}} = \text{SR\_B7}$
* **Landsat 8/9 OLI (`2013–2024`):** $\rho_{\text{NIR}} = \text{SR\_B5}$, $\rho_{\text{SWIR2}} = \text{SR\_B7}$

### B. Modified Normalized Difference Water Index (MNDWI)
Digunakan untuk mengisolasi tubuh air terbuka agar tidak memicu *false positive* akibat rendahnya pantulan inframerah pada air:
$$\text{MNDWI} = \frac{\rho_{\text{Green}} - \rho_{\text{SWIR1}}}{\rho_{\text{Green}} + \rho_{\text{SWIR1}}}$$

* **Landsat 7 ETM+ (`2000–2012`):** $\rho_{\text{Green}} = \text{SR\_B2}$, $\rho_{\text{SWIR1}} = \text{SR\_B5}$
* **Landsat 8/9 OLI (`2013–2024`):** $\rho_{\text{Green}} = \text{SR\_B3}$, $\rho_{\text{SWIR1}} = \text{SR\_B6}$

### C. Normalized Difference Vegetation Index (NDVI)
Digunakan sebagai kontrol kerapatan kanopi vegetasi hijau:
$$\text{NDVI} = \frac{\rho_{\text{NIR}} - \rho_{\text{Red}}}{\rho_{\text{NIR}} + \rho_{\text{Red}}}$$

---

## 2. Operasi Biner dan Agregasi Frekuensi Temporal (`2000–2024`)

### A. Mask Biner Tahunan
Untuk setiap tahun $t \in [2000, 2024]$ pada posisi piksel $(x, y)$ dalam grid terpadu 250 meter ($870 \times 536$ piksel):

$$B_t^{\text{Landsat}}(x, y) = \mathbb{I}\Big((\text{NBR} < 0{,}12) \ \land \ (\rho_{\text{SWIR2}} > 0{,}08) \ \land \ (\text{MNDWI} < 0{,}0) \ \land \ (\text{landMask} = 1)\Big)$$

$$B_t^{\text{MODIS}}(x, y) = \mathbb{I}\Big(\max_{m \in [1, 12]}\big(\text{BurnDate}_{t,m}(x, y)\big) > 0 \ \land \ (\text{landMask} = 1)\Big)$$

di mana $\text{landMask} = 1$ menandakan piksel daratan di luar masker badan air permanen `JRC/GSW1_4/GlobalSurfaceWater` (`max_extent != 1`). Piksel berawan atau *NoData* ditangani melalui `.unmask(0)` sebelum penjumlahan temporal.

### B. Akumulasi Frekuensi Piksel Terbakar
$$F(x, y) = \sum_{t=2000}^{2024} B_t(x, y)$$
Rentang nilai teoretis berada pada $F(x, y) \in [0, 25]$. Nilai empiris maksimum yang teramati pada dataset adalah `25` untuk Landsat dan `14` untuk MODIS.

---

## 3. Metrik Evaluasi Konsistensi Spasial (Landsat vs. MODIS)

Didefinisikan himpunan piksel pernah terbakar ($F \ge 1$) selama 25 tahun sebagai $A = \{(x, y) \mid F^{\text{Landsat}}(x, y) \ge 1\}$ dan $B = \{(x, y) \mid F^{\text{MODIS}}(x, y) \ge 1\}$ pada grid terpadu $250\text{ m}$ ($466.320$ total piksel).

### A. Formula Metrik Kesesuaian Himpunan
* **Intersection over Union (IoU / Jaccard Index):**
  $$\text{IoU}(A, B) = \frac{|A \cap B|}{|A \cup B|} = \frac{\text{TP}}{\text{TP} + \text{Omission}_{\text{MODIS}} + \text{Omission}_{\text{Landsat}}}$$
* **Dice Similarity Coefficient (F1-Score Spasial):**
  $$\text{Dice}(A, B) = \frac{2 \times |A \cap B|}{|A| + |B|} = \frac{2 \times \text{TP}}{2 \times \text{TP} + \text{Omission}_{\text{MODIS}} + \text{Omission}_{\text{Landsat}}}$$

### B. Ringkasan Empiris Metrik & Matriks Kesepakatan Spasial (`2000–2024`)

| Kategori / Metrik Evaluasi | Formula / Kondisi | Jumlah Piksel | Luas Area (ha) | Proporsi Grid |
| :--- | :--- | :---: | :---: | :---: |
| **0: Keduanya Tidak Terbakar** | $A = 0 \land B = 0$ | **323.784** | 2.023.650,00 | 69,43% |
| **1: Hanya Landsat Terbakar** *(MODIS Omission)* | $A = 1 \land B = 0$ | **8.381** | 52.381,25 | 1,80% |
| **2: Hanya MODIS Terbakar** *(Landsat Omission)* | $A = 0 \land B = 1$ | **112.472** | 702.950,00 | 24,12% |
| **3: Keduanya Sepakat Terbakar** *(Mutual Agreement / TP)* | $A = 1 \land B = 1$ | **21.683** | 135.518,75 | 4,65% |
| **Total Area Terbakar Landsat ($|A|$)** | $F^{\text{Landsat}} \ge 1$ | **30.064** | 187.900,00 | 6,45% |
| **Total Area Terbakar MODIS ($|B|$)** | $F^{\text{MODIS}} \ge 1$ | **134.155** | 838.468,75 | 28,77% |
| **Gabungan Area Terbakar ($|A \cup B|$)** | $A = 1 \lor B = 1$ | **142.536** | 890.850,00 | 30,57% |
| **Intersection over Union (IoU)** | $21.683 / 142.536$ | — | — | **0,1521 (15,21%)** |
| **Dice Similarity Coefficient** | $2 \times 21.683 / (30.064 + 134.155)$ | — | — | **0,2641 (26,41%)** |

![Evaluasi Metrik Konsistensi Spasial dan Pemisahan Spektral Landsat vs MODIS](output/perbandingan_metrik_landsat_modis.png)
*Gambar 1: Komparasi multi-aspek antara Landsat dan MODIS: (A) pemisahan ruang spektral MNDWI vs NBR sampel 2015 yang memperlihatkan isolasi kuadran bakar dari badan air dan vegetasi, (B) dekomposisi luas himpunan IoU dan Dice 2000–2024, (C) profil penampang melintang frekuensi pada baris 625, serta (D) distribusi proporsi kategori kesepakatan spasial.*

---

## 4. Perbandingan Peta Spasial, Efek Resolusi, dan Distribusi Frekuensi

### A. Peta Komparasi Spasial 4-Panel dan Korelasi Deforestasi
Perbandingan visual keseluruhan wilayah studi memperlihatkan bahwa kedua sensor memiliki tingkat kesesuaian tinggi pada zona inti lahan gambut di bagian tengah hingga selatan Kabupaten Pulang Pisau, sekaligus menunjukkan tereliminasinya perairan Laut Jawa dan Sungai Kahayan secara bersih setelah penerapan *water masking*.

![Peta Komparasi 4-Panel Landsat vs MODIS dan Deforestasi](output/peta_komparasi_4panel.png)
*Gambar 2: Perbandingan spasial (A) frekuensi Landsat 2000–2024, (B) frekuensi MODIS 2000–2024, (C) peta kesepakatan 4 kelas, dan (D) kronologi kehilangan kanopi hutan Hansen GFC 2001–2023.*

### B. Analisis Detail Efek Skala Resolusi (`30 m` vs. `500 m` pada Grid `250 m`)
Mengapa terdapat selisih estimasi luas sebesar $650.568,75\text{ ha}$ antara MODIS ($838.468,75\text{ ha}$) dan Landsat ($187.900,00\text{ ha}$)? Penyebab utamanya dapat diamati secara langsung pada jendela zoom $50 \times 50\text{ km}$ di kubah gambut selatan:
1. **Ketajaman Tepi Landsat (`MODIS Omission`, 8.381 px):** Kebakaran jalur sempit sepanjang saluran irigasi/kanal gambut atau petak ladang kecil mampu ditangkap piksel Landsat `30 m`, namun teredam oleh piksel kasar `500 m` MODIS.
2. **Efek Perataan Spasial MODIS & Asap Tebal (`Landsat Omission`, 112.472 px):** Satu piksel MODIS seluas $25\text{ ha}$ ($500 \times 500\text{ m}$) memetakan keseluruhan blok menjadi terbakar meski hanya sebagian luasan di dalamnya yang terbakar (*spatial smearing*), sementara sensor optik Landsat kerap terhalang kabut asap pekat pada tahun krisis El Niño.

![Komparasi Detail Efek Resolusi Spasial Landsat vs MODIS](output/zoom_resolusi_landsat_vs_modis.png)
*Gambar 3: Tinjauan jarak dekat area 50 x 50 km pada kubah gambut selatan (baris 550–750, kolom 150–350) yang memperlihatkan ketajaman struktur lokal Landsat (A), efek blok kasar 500 m MODIS (B), serta sebaran irisan sepakat vs omission error (C).*

### C. Distribusi Kelas Frekuensi dan Korelasi Deforestasi Hansen GFC

| Kelas Frekuensi Terbakar | Piksel Landsat | Luas Landsat (ha) | Piksel MODIS | Luas MODIS (ha) |
| :--- | :---: | :---: | :---: | :---: |
| **0 Tahun (Tidak Terbakar)** | 436.256 | 2.726.600,00 | 332.165 | 2.076.031,25 |
| **1 Tahun (Insidental)** | 22.584 | 141.150,00 | 48.693 | 304.331,25 |
| **2–4 Tahun (Rendah–Sedang)** | 6.098 | 38.112,50 | 62.993 | 393.706,25 |
| **5–8 Tahun (Sedang–Tinggi)** | 890 | 5.562,50 | 21.223 | 132.643,75 |
| **$\ge 9$ Tahun (Kronis)** | 492 | 3.075,00 | 1.246 | 7.787,50 |

![Distribusi Luas Wilayah Berdasarkan Kelas Frekuensi Terbakar](output/distribusi_frekuensi_terbakar.png)
*Gambar 4: Perbandingan luas per kelas frekuensi untuk keseluruhan grid (A) dan fokus zona terbakar F >= 1 (B).*

![Tren Deforestasi Tahunan Hansen GFC 2001-2023](output/tren_deforestasi_tahunan.png)
*Gambar 5: Tren tahunan kehilangan kanopi pohon (Hansen GFC 2001–2023) yang memuncak pasca kejadian El Niño. Dari total 1.417.425,0 ha (226.788 piksel) deforestasi, sebesar 462.206,2 ha (73.953 piksel atau 32,61%) berada di dalam zona kebakaran berulang (F >= 2).*

---

## 5. Evaluasi Luas Area (Hektar)
Untuk grid terpadu metrik seragam pada resolusi $250\text{ m}$ (luas tiap sel $A_{\text{cell}} = 250\text{ m} \times 250\text{ m} = 62.500\text{ m}^2$):
$$\text{Luas (Hektar)} = N_{\text{piksel}} \times \frac{A_{\text{cell}}}{10.000} = N_{\text{piksel}} \times 6{,}25\text{ ha}$$
