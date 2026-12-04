# Alur Transformasi Citra Satelit Landsat dan MODIS: Dari Data Mentah hingga Deteksi Area Terbakar

**Tugas Besar Pengolahan Citra Digital (PCD) — Politeknik Negeri Bandung**  
**Tim Peneliti:** Roufiel Hadi (241524028) & Amalia Khoerina (241524003)  
**Wilayah Studi:** Kabupaten Pulang Pisau, Provinsi Kalimantan Tengah (`2000–2024`)  
**Skrip Implementasi:** [gee/landsat_modis_fire_pipeline.js](gee/landsat_modis_fire_pipeline.js)

---

Dokumen ini menjelaskan secara teknis dan matematis bagaimana **satu unit citra tahunan** pada dua platform sensor yang berbeda—**Landsat Surface Reflectance (30 m)** dan **MODIS Burned Area MCD64A1 (500 m)**—diproses langkah demi langkah dari **data mentah (*raw product*)** hingga menjadi **peta biner deteksi area terbakar ($B_t \in \{0, 1\}$)**, matriks kesepakatan spasial, dan penyusun akumulasi frekuensi jangka panjang. Seluruh contoh angka empiris dan nama berkas pada dokumen ini merujuk langsung pada hasil ekstraksi tahun sampel **2015** (puncak kebakaran gambut El Niño) yang tersimpan di direktori `Dataset/`.

---

## 1. Gambaran Umum Arsitektur Transformasi Citra

```mermaid
flowchart TD
    subgraph ENV["Pra-Pemrosesan Spasial Bersama"]
        AOI["1. Batas Wilayah Kab. Pulang Pisau - FAO GAUL 2015"]
        JRC["2. JRC GSW1_4 max_extent == 1 -> Badan Air"]
        MASK["3. Masker Daratan Murni landMask - 400.333 px Daratan / 65.987 px Air"]
        GRID["4. Grid Terpadu 250 m - EPSG:3857 ke EPSG:4326 870 x 536 px"]
        AOI --> MASK
        JRC --> MASK
    end

    subgraph L8["Jalur Landsat 7/8/9 Collection 2 Level-2 - 30 m"]
        L_RAW["1. Citra Mentah Level-2 DN uint16 - Kemarau 1 Jul s.d. 30 Nov"]
        L_QA["2. Cloud and Shadow Masking - QA_PIXEL Bit 3 dan Bit 4 == 0"]
        L_MED["3. Reduksi Median dan Scaling - rho = DN * 0.0000275 - 0.2"]
        L_IDX["4. Ekstraksi Fitur Spektral - NBR, MNDWI, NDVI"]
        L_BIN["5. Klasifikasi Biner - NBR < 0.12, SWIR2 > 0.08, MNDWI < 0, landMask"]
        L_RAW --> L_QA --> L_MED --> L_IDX --> L_BIN
    end

    subgraph MOD["Jalur NASA MODIS MCD64A1 Collection 6.1 - 500 m"]
        M_RAW["1. Produk Bulanan BurnDate - 1 Jan s.d. 31 Des"]
        M_MAX["2. Reduksi Maksimum Tahunan max dan unmask 0 - DOY 1..366"]
        M_BIN["3. Binarisasi Kejadian Api - BurnDate > 0"]
        M_MASK["4. Masking Badan Air - AND landMask"]
        M_RAW --> M_MAX --> M_BIN --> M_MASK
    end

    MASK --> L_BIN
    MASK --> M_MASK
    L_BIN --> L_250["Biner Landsat 250 m: Bt_Landsat"]
    M_MASK --> M_250["Biner MODIS 250 m: Bt_MODIS"]
    GRID --> L_250
    GRID --> M_250
    L_250 & M_250 --> AGR["Evaluasi Kesepakatan Spasial dan Stack 25 Tahun"]
```

---

## 2. Pra-Kondisi Spasial dan Masker Badan Air

Sebelum citra Landsat dan MODIS diproses, kedua sensor harus menggunakan definisi wilayah dan masker daratan yang identik agar hasil deteksinya dapat dibandingkan piksel demi piksel.

### A. Pembatasan Wilayah Studi (*Area of Interest*)
1. Geometri poligon diambil dari `FAO/GAUL/2015/level2` dengan filter `ADM1_NAME = 'Kalimantan Tengah'` dan `ADM2_NAME = 'Pulang Pisau'`.
2. Seluruh citra dipotong (*clipped*) terhadap batas poligon tersebut (atau *fallback polygon* `[113.45, -1.70]` hingga `[114.65, -3.65]` apabila geometri kosong).
3. Ketika diekspor ke GeoTIFF (`EPSG:4326`, resolusi piksel $0{,}0022457882^\circ$ yang disetarakan dengan `EPSG:3857` pada skala `250 m`), seluruh lapisan menghasilkan matriks seragam berukuran **$870 \text{ baris} \times 536 \text{ kolom} = 466.320 \text{ piksel}$** dengan luas nominal **$6{,}25 \text{ ha/piksel}$**.

### B. Pembuatan Masker Daratan Permanen (JRC Global Surface Water)
Pada analisis penginderaan jauh menggunakan indeks terbakar (terutama NBR), tubuh air seperti Laut Jawa, Teluk Sebangau, Sungai Kahayan, dan Sungai Sebangau memiliki pantulan inframerah sangat rendah sehingga sering keliru terdeteksi sebagai bekas kebakaran (*false positive*). Untuk mencegah kesalahan tersebut, dibentuk masker daratan dari `JRC/GSW1_4/GlobalSurfaceWater`:

```javascript
var gsw = ee.Image("JRC/GSW1_4/GlobalSurfaceWater");
var permanentWater = gsw.select('max_extent').eq(1);
var landMask = permanentWater.not().clip(aoi);
```

* **`max_extent == 1`:** Menandai seluruh piksel yang pernah tercatat sebagai badan air terbuka permanen/historis.
* **Statistik Empiris (`Lingkungan_Tahap3_Masker_Daratan_JRC.tif`):**
  * Piksel bernilai `0` (Badan Air): **65.987 piksel** ($412.418,75\text{ ha}$ atau $14{,}15\%$ dari *bounding grid*).
  * Piksel bernilai `1` (Daratan Murni): **400.333 piksel** ($2.502.081,25\text{ ha}$ atau $85{,}85\%$ dari *bounding grid*).

---

## 3. Pipeline Transformasi Satu Citra Landsat (Raw ke Biner Terbakar)

Untuk setiap tahun $t \in [2000, 2024]$, **satu citra analisis Landsat** tidak berasal dari satu adegan (*scene*) tunggal, melainkan dibangun dari komposit seluruh adegan bersih sepanjang puncak musim kemarau agar tertutupnya awan tropis dapat diminimalkan.

### Tahap 1: Akuisisi Koleksi Citra Mentah (`Collection 2 Tier 1 Level-2`)
* **Jendela Akuisisi Tahunan:** `1 Juli` hingga `30 November` (`t-07-01` s.d. `t-11-30`), disesuaikan dengan musim kemarau dan puncak kerawanan kebakaran gambut di Kalimantan Tengah.
* **Penyelarasan Kanal Lintas Generasi Sensor (30 m):**
  Karena sensor berganti pada tahun 2013, penamaan kanal diseragamkan (*band harmonization*) ke alias spektral standar:

| Kanal Fisikawi | Landsat 7 ETM+ (`2000–2012`) | Landsat 8/9 OLI (`2013–2024`) | Fungsi Utama dalam Deteksi |
| :--- | :---: | :---: | :--- |
| **Blue** *(sampel visual)* | `SR_B1` | `SR_B2` | Visualisasi komposit warna asli (*True Color*) |
| **Green** | `SR_B2` | `SR_B3` | Penghitungan indeks air MNDWI dan kanal biru pada *False Color* |
| **Red** | `SR_B3` | `SR_B4` | Penghitungan indeks vegetasi NDVI |
| **NIR** (*Near-Infrared*) | `SR_B4` | `SR_B5` | Sensitif terhadap struktur sel vegetasi sehat (menurun drastis saat terbakar) |
| **SWIR-1** (*Shortwave IR 1*) | `SR_B5` | `SR_B6` | Diserap kuat oleh air; digunakan bersama Green dalam MNDWI |
| **SWIR-2** (*Shortwave IR 2*) | `SR_B7` | `SR_B7` | Pantulan meningkat tajam pada tanah terbuka kering dan arang sisa bakaran |

### Tahap 2: *Cloud & Cloud Shadow Masking* (Operasi Bitwise `QA_PIXEL`)
Setiap adegan citra mentah masih membawa awan dan bayangan awan. Bayangan awan sangat gelap pada NIR dan SWIR, sehingga berpotensi menipu algoritma deteksi api. Fungsi `maskLandsatSR(img)` menyaring piksel dengan memeriksa band bitmask `QA_PIXEL`:

```javascript
function maskLandsatSR(img) {
  var qa = img.select('QA_PIXEL');
  var mask = qa.bitwiseAnd(1 << 3).eq(0).and(qa.bitwiseAnd(1 << 4).eq(0));
  return img.updateMask(mask);
}
```

* **Bit ke-3 (`1 << 3 = 8`):** Flag piksel *Cloud* (awan).
* **Bit ke-4 (`1 << 4 = 16`):** Flag piksel *Cloud Shadow* (bayangan awan).
* Operasi `bitwiseAnd(...).eq(0)` memastikan hanya piksel dengan langit cerah bebas awan dan bebas bayangan awan yang lolos ke tahap komposit.

### Tahap 3: Reduksi Temporal Median dan Kalibrasi Radiometrik (*Surface Reflectance Scaling*)
Kumpulan adegan yang sudah bersih dari awan digabungkan menjadi **satu citra komposit tahunan** menggunakan operator `.median()`, lalu nilai *Digital Number* (`DN` mentah bertipe integer 16-bit Collection 2) dikonversi menjadi **reflektansi permukaan fisik** ($\rho$):

$$\rho_{\lambda}(x, y) = \text{DN}_{\lambda,\text{median}}(x, y) \times 0{,}0000275 - 0{,}2$$

**Alasan pemilihan `.median()`:**
1. Menghilangkan lonjakan reflektansi sesaat akibat tipisnya kabut asap (*haze/smoke*) atau awan tipis yang terlewat oleh `QA_PIXEL`.
2. Meredam efek artefak garis hitam *SLC-off* pada citra Landsat 7 (`2003–2012`).
3. Menstabilkan nilai reflektansi tanah/arang yang bertahan di permukaan setelah kebakaran berlalu.

**Hasil Keluaran Tahap 1–3 (Tahun Sampel 2015):**
* `Landsat_2015_Tahap1_Komposit_TrueColor.tif`: Komposit RGB (`red`, `green`, `blue`), `min: 0.0`, `max: 0.3`, `gamma: 1.2` -> `uint8` 3-kanal.
* `Landsat_2015_Tahap1_Komposit_FalseColor.tif`: Komposit RGB (`swir2`, `nir`, `green`), `min: 0.0`, `max: 0.4`, `gamma: 1.2` -> `uint8` 3-kanal. Vegetasi sehat tampil hijau cerah (dominan NIR), sedangkan lahan terbakar tampil merah kecokelatan hingga gelap (dominan SWIR-2).

### Tahap 4: Transformasi Fitur Spektral (NBR, MNDWI, dan NDVI)
Dari citra reflektansi $\rho$ hasil komposit, dihitung indeks spektral berbasis rasio ternormalisasi (*normalized difference*):

1. **Normalized Burn Ratio (NBR):**
   $$\text{NBR}(x, y) = \frac{\rho_{\text{NIR}}(x, y) - \rho_{\text{SWIR2}}(x, y)}{\rho_{\text{NIR}}(x, y) + \rho_{\text{SWIR2}}(x, y)}$$
   * Vegetasi hutan gambut sehat memantulkan NIR tinggi dan menyerap SWIR-2 sehingga $\text{NBR} \gg 0$ (umumnya $0{,}5 - 0{,}85$).
   * Lahan gambut terbakar kehilangan daun hijau (NIR turun tajam) dan menyisakan arang/tanah kering (SWIR-2 naik), menghasilkan $\text{NBR}$ rendah atau negatif ($< 0{,}12$).
   * *Statistik `Landsat_2015_Tahap2_Indeks_NBR.tif` (`float32`):* rentang valid $[-0{,}9994,\ 0{,}9260]$, rata-rata $0{,}5581$, median $0{,}6536$, serta $11.092$ piksel `NaN` (tertutup awan/asap persisten sepanjang Juli–November 2015).

2. **Modified Normalized Difference Water Index (MNDWI):**
   $$\text{MNDWI}(x, y) = \frac{\rho_{\text{Green}}(x, y) - \rho_{\text{SWIR1}}(x, y)}{\rho_{\text{Green}}(x, y) + \rho_{\text{SWIR1}}(x, y)}$$
   * Air terbuka memantulkan spektrum hijau lebih baik daripada SWIR-1 sehingga menghasilkan $\text{MNDWI} > 0$, sedangkan arang, tanah kering, dan vegetasi memiliki pantulan SWIR-1 lebih tinggi daripada Green sehingga menghasilkan $\text{MNDWI} < 0$.
   * *Statistik `Landsat_2015_Tahap2_Indeks_MNDWI.tif` (`float32`):* rentang valid $[-0{,}9984,\ 0{,}8668]$, rata-rata $-0{,}3033$, median $-0{,}4273$.

3. **Normalized Difference Vegetation Index (NDVI) *(indeks pembanding kanopi)*:**
   $$\text{NDVI}(x, y) = \frac{\rho_{\text{NIR}}(x, y) - \rho_{\text{Red}}(x, y)}{\rho_{\text{NIR}}(x, y) + \rho_{\text{Red}}(x, y)}$$
   * *Statistik `Landsat_2015_Tahap2_Indeks_NDVI.tif` (`float32`):* rentang valid $[-0{,}9997,\ 0{,}9672]$, rata-rata $0{,}6074$, median $0{,}7599$.

### Tahap 5: Klasifikasi Biner Multi-Kriteria dan Uji Ablasi Penyaringan
Satu piksel Landsat diklasifikasikan sebagai **terbakar ($B_t^{\text{Landsat}} = 1$)** hanya jika memenuhi **keempat syarat konjungsi logika** berikut secara bersamaan:

$$B_t^{\text{Landsat}}(x, y) = \mathbb{I}\Big( (\text{NBR} < 0{,}12) \ \land \ (\rho_{\text{SWIR2}} > 0{,}08) \ \land \ (\text{MNDWI} < 0{,}0) \ \land \ (\text{landMask} = 1) \Big)$$

Piksel yang tidak memenuhi aturan atau bernilai kosong (*masked* akibat awan) diisi menjadi `0` melalui `.unmask(0)` dan dikonversi ke `uint8` (`.toByte()`).

**Bukti Kuantitatif Pentingnya Penyaringan Berlapis (Data Empiris Tahun 2015):**

| Tahap Aturan Seleksi Landsat (2015) | Jumlah Piksel Terjaring | Luas Area (ha) | Analisis Dampak Penyaringan |
| :--- | :---: | :---: | :--- |
| 1. Hanya $\text{NBR} < 0{,}12$ *(tanpa filter air)* | **29.306** | 183.162,50 | Masih memasukkan hampir seluruh piksel laut, muara, dan perairan lembap. |
| 2. Ditambah $\text{MNDWI} < 0{,}0$ | **2.647** | 16.543,75 | Membuang **26.659 piksel** perairan terbuka dan permukaan tergenang. |
| 3. Ditambah $\text{landMask} = 1$ *(JRC Water Mask)* | **2.116** | 13.225,00 | Membuang tambahan **531 piksel** sungai sempit/keruh (*mixed pixel* tepi sungai). |
| 4. Ditambah $\rho_{\text{SWIR2}} > 0{,}08$ *(Final)* | **2.116** | **13.225,00** | Mengonfirmasi seluruh **2.116 piksel** memiliki pantulan arang/tanah kering nyata. |

### Tahap 6: Harmonisasi ke Grid Terpadu 250 m
Masker biner resolusi 30 m diproyeksikan ke `targetProjection = ee.Projection('EPSG:3857').atScale(250)` dan diekspor dalam CRS `EPSG:4326` menjadi `Landsat_2015_Tahap4_Biner_Terbakar.tif` (`uint8`, `870 x 536` piksel, `0 = 464.204 px`, `1 = 2.116 px`).

![Visualisasi Tahap Demi Tahap Transformasi Satu Citra Landsat 2015](output/pipeline_landsat_tahap_demi_tahap.png)
*Gambar 1: Rangkaian visual transformasi satu citra Landsat tahun sampel 2015 dari komposit warna alami (A), warna semu penonjol arang (B), indeks spektral NBR (C) dan MNDWI (D), masker badan air JRC (E), hingga hasil akhir deteksi biner terbakar (F).*

---

## 4. Pipeline Transformasi Satu Citra MODIS (Raw `MCD64A1` ke Biner Terbakar)

Berbeda dengan Landsat yang berupa citra reflektansi optik yang harus dihitung indeks spektralnya secara manual, sensor NASA Terra/Aqua MODIS pada koleksi `MODIS/061/MCD64A1` sudah berupa **produk deteksi area terbakar bulanan standar NASA** dengan resolusi spasial **500 meter**.

### Tahap 1: Akuisisi Produk Bulanan `MODIS/061/MCD64A1`
* **Jendela Akuisisi Tahunan:** Satu tahun kalender penuh dari `1 Januari` hingga `31 Desember` (`t-01-01` s.d. `t-12-31`), menghimpun hingga 12 lapisan raster bulanan per tahun.
* **Band yang Diekstrak:** `BurnDate`.
* **Representasi Nilai Mentah:**
  * `0` atau *masked*: Tidak ada kejadian kebakaran pada bulan tersebut.
  * `1` hingga `366`: *Julian Day of Year* (DOY), yaitu hari ke berapa dalam satu tahun kalender piksel tersebut terdeteksi terbakar berdasarkan algoritma NASA (menggabungkan penurunan indeks spektral peka bakaran harian MODIS dan titik panas aktif MOD14/MYD14).

### Tahap 2: Reduksi Komposit Maksimum Tahunan (`.max().unmask(0)`)
```javascript
var annual = modisCol.filterDate(start, end).select('BurnDate');
var maxBurn = annual.max().unmask(0);
```

* **Mengapa `.max()` (bukan `.median()`)?** Karena setiap berkas bulanan hanya mengisi nilai DOY pada bulan terjadinya api dan membiarkan bulan lainnya kosong (`0`/*masked*). Apabila digunakan `.median()`, kejadian kebakaran yang hanya muncul 1 bulan dalam setahun akan terhapus menjadi `0`. Operator `.max()` menangkap kejadian kebakaran terakhir/tertinggi yang pernah terjadi sepanjang 12 bulan tersebut.
* **Peran `.unmask(0)`:** Memastikan piksel yang tidak pernah terbakar (atau pada tahun awal dengan rekaman bulan parsial seperti tahun 2000) dikonversi tegas menjadi `0` bukan `NoData`.
* **Statistik Empiris (`MODIS_2015_Tahap1_Raw_BurnDate.tif`, `float32`):**
  * Total piksel dengan nilai mentah `BurnDate > 0`: **31.141 piksel**.
  * Rentang hari terbakar yang terekam pada tahun 2015: **DOY 183 (`2 Juli 2015`)** hingga **DOY 360 (`26 Desember 2015`)**, membuktikan aktivitas kebakaran gambut berlangsung hingga akhir Desember 2015.

### Tahap 3: Binarisasi Kejadian Kebakaran (`maxBurn.gt(0)`)
Nilai tanggal kontinu DOY ($1–366$) disederhanakan menjadi mask biner kejadian api tahunan:

$$B_t^{\text{MODIS, raw}}(x, y) = \mathbb{I}\big(\text{BurnDate}_{\max}(x, y) > 0\big)$$

Semua piksel yang terbakar pada tanggal berapa pun di tahun tersebut langsung bernilai `1`, sedangkan piksel tidak terbakar tetap `0`.

### Tahap 4: Masking Badan Air Permanen (`.and(landMask)`)
```javascript
var burned = maxBurn.gt(0).and(landMask).rename('burned_modis').clip(aoi);
```

Karena sel asli MODIS berukuran $500 \times 500\text{ m}$, piksel terbakar di dekat sungai atau pesisir berpotensi meluber (*spillover*) ke wilayah perairan. Penerapan `.and(landMask)` memastikan batas daratan identik dengan Landsat:
* **Dampak Empiris Tahun 2015 (`MODIS_2015_Tahap4_Biner_Terbakar.tif`):** Dari **31.141 piksel** mentah `BurnDate > 0`, sebanyak **214 piksel** yang tumpang tindih dengan badan air tersaring keluar sehingga menyisakan **30.927 piksel** ($193.293,75\text{ ha}$) terbakar murni di daratan.

### Tahap 5: Reproyeksi ke Grid Terpadu 250 m
Masker biner MODIS dikonversi ke `uint8` (`toByte()`), direproyeksi ke `targetProjection` (`250 m`), dan diekspor menjadi grid `870 x 536` piksel yang sejajar penuh secara spasial dengan hasil Landsat.

![Transformasi Citra MODIS MCD64A1 dan Uji Ablasi Filter Air 2015](output/pipeline_modis_dan_ablasi.png)
*Gambar 2: Alur transformasi MODIS 2015 dari produk mentah DOY BurnDate (A) menuju deteksi biner bebas air (B), peta kesepakatan spasial tahun sampel 2015 (C), serta bukti kuantitatif penyaringan false positive air bertahap pada Landsat (D).*

---

## 5. Komparasi Mekanisme dan Studi Kasus Piksel Nyata Tahun 2015

### A. Perbandingan Teknis Landsat vs. MODIS pada Tingkat Citra Tunggal

| Aspek Pengolahan Citra | Pipeline Landsat (`2000–2024`) | Pipeline MODIS (`2000–2024`) |
| :--- | :--- | :--- |
| **Sumber Produk GEE** | `LANDSAT/LE07`, `LC08`, `LC09` `C02/T1_L2` | `MODIS/061/MCD64A1` |
| **Resolusi Spasial Asli** | **30 meter** (detail tinggi, batas tepi tajam) | **500 meter** (kasar, rentan efek perataan spasial) |
| **Jendela Temporal per Citra** | Musim kemarau (`1 Juli – 30 November`) | 1 tahun penuh (`1 Januari – 31 Desember`) |
| **Masukan Mentah** | *Digital Number* `uint16` -> skala reflektansi $\rho$ | *Julian Day of Year* (`BurnDate` `0..366`) |
| **Penanganan Awan & Asap** | *Bitwise* `QA_PIXEL` + komposit `median()` | Produk komposit harian MODIS + *active fire hotspots* |
| **Kriteria Deteksi Bakar** | $\text{NBR} < 0{,}12 \land \rho_{\text{SWIR2}} > 0{,}08 \land \text{MNDWI} < 0 \land \text{landMask}$ | $\text{BurnDate}_{\max} > 0 \land \text{landMask}$ |
| **Luas Terdeteksi Sampel 2015** | **2.116 piksel** ($13.225,00\text{ ha}$) | **30.927 piksel** ($193.293,75\text{ ha}$) |

**Mengapa hasil deteksi sampel tahun 2015 antara MODIS dan Landsat berbeda jauh?**  
Berdasarkan data empiris `Agreement_2015_Tahap5_Kesepakatan_Spasial.tif` (`Tidak Terbakar = 433.851 px`, `Hanya Landsat = 1.543 px`, `Hanya MODIS = 30.353 px`, `Sepakat Keduanya = 573 px`), terdapat tiga faktor fisikawi utama yang menyebabkan *Landsat Omission* tinggi pada tahun krisis 2015:
1. **Kabut Asap Ekstrem (*Dense Haze*):** Pada puncak Mega El Niño 2015, hanya beroperasi satu sensor optik (Landsat 8 dengan periode ulang 16 hari). Kabut asap tebal menutupi wilayah gambut selama berminggu-minggu sehingga meninggalkan `11.092` piksel `NaN` pada `NBR` dan membuat sebagian komposit median gagal merekam bekas kebakaran sebelum vegetasi semak mulai menghijau kembali. Sebaliknya, MODIS melintas setiap hari dan memadukan anomali suhu titik api aktif (*thermal hotspots*).
2. **Batas Jendela Waktu Akhir Tahun:** `MODIS_2015_Tahap1_Raw_BurnDate.tif` mencatat kejadian api hingga **DOY 360 (26 Desember 2015)**, sedangkan komposit Landsat dibatasi hingga `30 November` (DOY 334).
3. **Efek Perluasan Spasial 500 m (*Spatial Smearing*):** Satu kejadian kebakaran kecil di dalam sel $500 \times 500\text{ m}$ MODIS dapat menandai seluruh sel ($4$ sel pada grid $250\text{ m}$) sebagai terbakar.

### B. Penelusuran Nilai Empiris pada Piksel Nyata Tahun 2015

Tabel berikut memperlihatkan angka aktual yang terekam pada empat lokasi piksel berbeda pada grid `870 x 536` dataset hasil GEE tahun 2015:

| Tahap / Variabel Nilai | Piksel A: Lahan Gambut Terbakar *(Sepakat)* | Piksel B: Hutan / Vegetasi Alami | Piksel C: Sungai Kahayan *(Tepi Daratan)* | Piksel D: Perairan Terbuka *(Pesisir Selatan)* |
| :--- | :---: | :---: | :---: | :---: |
| **Posisi Matriks `(baris, kolom)`** | `(633, 185)` | `(394, 153)` | `(339, 264)` | `(832, 383)` |
| **Koordinat Geografis `(Lat, Lon)`** | `-3.12052°, 113.86483°` | `-2.58378°, 113.79297°` | `-2.46026°, 114.04225°` | `-3.56743°, 114.30950°` |
| **Komposit *True Color* `(R, G, B)`** | `(51, 58, 37)` | `(34, 49, 30)` | `(109, 120, 121)` | `(22, 52, 23)` |
| **Komposit *False Color* `(R, G, B)`** | `(104, 84, 46)` *(cokelat arang)* | `(35, 194, 39)` *(hijau NIR tinggi)* | `(122, 134, 95)` *(campuran sedimen)* | `(18, 8, 41)` *(gelap/biru air)* |
| **Indeks Spektral `NBR`** | **`-0.1286`** (`< 0.12`, lolos) | `+0.7756` (`>= 0.12`, ditolak) | **`+0.0557`** (`< 0.12`, lolos NBR) | **`-0.4808`** (`< 0.12`, lolos NBR) |
| **Indeks Spektral `MNDWI`** | **`-0.5853`** (`< 0`, bukan air) | `-0.4179` (`< 0`, daratan) | `-0.2578` *(piksel campuran keruh)* | **`+0.4380`** (`>= 0`, **ditolak MNDWI**) |
| **Indeks Spektral `NDVI`** | `+0.4144` | `+0.8327` | `+0.2583` | `-0.4497` |
| **Masker JRC `landMask`** | **`1`** *(daratan murni)* | `1` *(daratan murni)* | **`0`** (**ditolak JRC**) | **`0`** (**ditolak JRC**) |
| **Biner Landsat 2015 (`BL`)** | **`1` (Terbakar)** | `0` (Aman) | `0` (Tereliminasi JRC) | `0` (Tereliminasi MNDWI + JRC) |
| **MODIS Raw `BurnDate`** | **`246`** *(3 September 2015)* | `0` | `0` | `0` |
| **Biner MODIS 2015 (`BM`)** | **`1` (Terbakar)** | `0` (Aman) | `0` (Aman) | `0` (Aman) |
| **Kesepakatan 2015 / Frek. 25 Thn** | `Agreement = 3` *(L: 13 thn, M: 4 thn)* | `Agreement = 0` *(L: 0, M: 0)* | `Agreement = 0` *(Air Bersih)* | `Agreement = 0` *(Air Bersih)* |

> [!NOTE]
> Perhatikan perbedaan **Piksel C** dan **Piksel D** pada tabel di atas: pada perairan terbuka (**Piksel D**), `MNDWI = +0.4380` langsung mendeteksi air. Namun pada perairan sungai sempit/keruh yang bercampur piksel tepian (**Piksel C**, Sungai Kahayan), `NBR = +0.0557` dan `MNDWI = -0.2578` gagal menghentikan klasifikasi palsu secara spektral—dan di sinilah peran krusial **Masker JRC Global Surface Water (`landMask = 0`)** untuk menyingkirkan *commission error* badan air secara tuntas.

---

## 6. Agregasi dari Citra Tunggal Menjadi Produk Multi-Tahun (2000–2024)

Setelah fungsi transformasi di atas dipetakan (`years.map(...)`) untuk seluruh tahun $t \in \{2000, 2001, \dots, 2024\}$:

1. **Multi-Band Stack 25 Tahun:** Seluruh 25 layer biner tahunan disusun ke dalam satu berkas GeoTIFF multi-band (`Landsat_Stack_Biner_2000_2024.tif` dan `MODIS_Stack_Biner_2000_2024.tif`) dengan nama band `year_2000` hingga `year_2024`.
2. **Akumulasi Frekuensi Terbakar ($F(x, y) = \sum_{t=2000}^{2024} B_t(x, y)$):**
   * `Frekuensi_Terbakar_Landsat_2000_2024.tif` (`uint8`, rentang `0–25`): **30.064 piksel** ($187.900,0\text{ ha}$) terbakar minimal 1 kali.
   * `Frekuensi_Terbakar_MODIS_2000_2024.tif` (`uint8`, rentang `0–14`): **134.155 piksel** ($838.468,8\text{ ha}$) terbakar minimal 1 kali.
3. **Evaluasi Konsistensi Spasial (IoU & Dice):**
   * Irisan sepakat (*Intersection*): **21.683 piksel** ($135.518,8\text{ ha}$).
   * Gabungan (*Union*): **142.536 piksel** ($890.850,0\text{ ha}$).
   * **IoU:** $0{,}1521\ (15{,}21\%)$ | **Dice Coefficient:** $0{,}2641\ (26{,}41\%)$.

---

## 7. Daftar Berkas Raster Tahapan Inferensi di `Dataset/`

| Tahap Proses | Nama Berkas GeoTIFF | Tipe Data | Rentang Nilai |
| :--- | :--- | :---: | :--- |
| Tahap 1 (Landsat Visual RGB) | `Landsat_2015_Tahap1_Komposit_TrueColor.tif` | `uint8 (3 ch)` | `0–255` |
| Tahap 1 (Landsat False Color) | `Landsat_2015_Tahap1_Komposit_FalseColor.tif` | `uint8 (3 ch)` | `0–255` |
| Tahap 2A (Indeks NBR) | `Landsat_2015_Tahap2_Indeks_NBR.tif` | `float32` | `-0.9994` s.d. `0.9260` |
| Tahap 2B (Indeks MNDWI) | `Landsat_2015_Tahap2_Indeks_MNDWI.tif` | `float32` | `-0.9984` s.d. `0.8668` |
| Tahap 2C (Indeks NDVI) | `Landsat_2015_Tahap2_Indeks_NDVI.tif` | `float32` | `-0.9997` s.d. `0.9672` |
| Tahap 3 (Masker Air JRC) | `Lingkungan_Tahap3_Masker_Daratan_JRC.tif` | `uint8` | `0` (Air), `1` (Daratan) |
| Tahap 4 (Biner Landsat 2015) | `Landsat_2015_Tahap4_Biner_Terbakar.tif` | `uint8` | `0` (Aman), `1` (Terbakar) |
| Tahap 1 (MODIS Raw BurnDate) | `MODIS_2015_Tahap1_Raw_BurnDate.tif` | `float32` | `0` atau DOY `183–360` |
| Tahap 4 (Biner MODIS 2015) | `MODIS_2015_Tahap4_Biner_Terbakar.tif` | `uint8` | `0` (Aman), `1` (Terbakar) |
| Tahap 5 (Kesepakatan 2015) | `Agreement_2015_Tahap5_Kesepakatan_Spasial.tif` | `uint8` | `0, 1, 2, 3` |
| Multi-Band Stack 25 Tahun | `Landsat_Stack_Biner_2000_2024.tif` & `MODIS_Stack_Biner_2000_2024.tif` | `uint8 (25 ch)` | `0, 1` per band tahunan |
| Akumulasi Frekuensi Akhir | `Frekuensi_Terbakar_Landsat_2000_2024.tif` & `Frekuensi_Terbakar_MODIS_2000_2024.tif` | `uint8` | `0–25` (L), `0–14` (M) |
