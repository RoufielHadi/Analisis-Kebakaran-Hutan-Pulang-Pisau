"""
TUGAS BESAR PENGOLAHAN CITRA DIGITAL (PCD) - SEMESTER 5
PROGRAM STUDI D4 TEKNIK INFORMATIKA - POLITEKNIK NEGERI BANDUNG (POLBAN)

Topik     : Analisis Frekuensi Area Terbakar Berulang & Konsistensi Spasial (Landsat vs. MODIS)
Lokasi    : Kabupaten Pulang Pisau, Kalimantan Tengah (Periode 2000-2024)
Mahasiswa : 1. Roufiel Hadi (241524028)
            2. Amalia Khoerina (241524003)
"""

import os

# Konfigurasi thread OpenBLAS dan MKL untuk stabilitas lingkungan Windows/Linux
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import cv2
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

PIXEL_SIZE_M = 250.0
PIXEL_HA = (PIXEL_SIZE_M * PIXEL_SIZE_M) / 10000.0  # 6.25 ha per piksel


def get_base_dir():
    """Mendeteksi lokasi direktori dataset GeoTIFF."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(current_dir, "Dataset"),
        os.path.join(current_dir, "..", "Dataset"),
        os.path.join(os.getcwd(), "Dataset"),
        os.path.join(os.getcwd(), "Analisis Kebakaran Hutan di Pulang Pisau", "Dataset"),
        "/content/Dataset",
        "/content/Analisis-Kebakaran-Hutan-Pulang-Pisau/Dataset",
    ]
    for candidate in candidates:
        if os.path.exists(candidate) and any(f.endswith(".tif") for f in os.listdir(candidate)):
            return os.path.abspath(candidate)
    return os.path.join(current_dir, "Dataset")


def resolve_file(dataset_dir, candidates):
    """Memilih berkas pertama yang tersedia dari daftar prioritas nama berkas."""
    for name in candidates:
        if os.path.exists(os.path.join(dataset_dir, name)):
            return name
    return candidates[0]


def load_dataset(dataset_dir):
    """Memuat raster inti serta raster tahapan inferensi 2015 bila tersedia."""
    core_files = {
        "landsat": resolve_file(
            dataset_dir,
            ["Frekuensi_Terbakar_Landsat_2000_2024.tif", "Frekuensi_Terbakar_Landsat_2001_2024.tif"],
        ),
        "modis": resolve_file(
            dataset_dir,
            ["Frekuensi_Terbakar_MODIS_2000_2024.tif", "Frekuensi_Terbakar_MODIS_2001_2024.tif"],
        ),
        "agreement": "Spatial_Agreement_Landsat_MODIS_Pulang_Pisau.tif",
        "deforest": "Kronologi_Deforestasi_Hansen_Pulang_Pisau.tif",
    }
    stage_files = {
        "tc_2015": "Landsat_2015_Tahap1_Komposit_TrueColor.tif",
        "fc_2015": "Landsat_2015_Tahap1_Komposit_FalseColor.tif",
        "nbr_2015": "Landsat_2015_Tahap2_Indeks_NBR.tif",
        "mndwi_2015": "Landsat_2015_Tahap2_Indeks_MNDWI.tif",
        "ndvi_2015": "Landsat_2015_Tahap2_Indeks_NDVI.tif",
        "land_mask": "Lingkungan_Tahap3_Masker_Daratan_JRC.tif",
        "l_bin_2015": "Landsat_2015_Tahap4_Biner_Terbakar.tif",
        "m_raw_2015": "MODIS_2015_Tahap1_Raw_BurnDate.tif",
        "m_bin_2015": "MODIS_2015_Tahap4_Biner_Terbakar.tif",
        "agr_2015": "Agreement_2015_Tahap5_Kesepakatan_Spasial.tif",
    }

    rasters = {}
    print(f"[INFO] Membaca raster dari direktori: {dataset_dir}")
    for key, fname in core_files.items():
        path = os.path.join(dataset_dir, fname)
        if not os.path.exists(path):
            raise FileNotFoundError(f"[ERROR] File GeoTIFF tidak ditemukan: {path}")
        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        rasters[key] = img
        print(f"    -> {fname} [Shape: {img.shape}, Dtype: {img.dtype}]")

    for key, fname in stage_files.items():
        path = os.path.join(dataset_dir, fname)
        if os.path.exists(path):
            rasters[key] = cv2.imread(path, cv2.IMREAD_UNCHANGED)

    return rasters


def build_agreement_map(f_landsat, f_modis):
    """Membangun matriks kesepakatan spasial 4-kelas langsung dari frekuensi Landsat & MODIS."""
    l_burned = f_landsat >= 1
    m_burned = f_modis >= 1
    agreement = np.zeros_like(f_landsat, dtype=np.uint8)
    agreement[l_burned & (~m_burned)] = 1
    agreement[(~l_burned) & m_burned] = 2
    agreement[l_burned & m_burned] = 3
    return agreement


def classify_frequency(arr):
    """Mengelompokkan frekuensi tahunan menjadi 5 tingkat kerawanan."""
    cls = np.zeros_like(arr, dtype=np.uint8)
    cls[arr == 1] = 1
    cls[(arr >= 2) & (arr <= 4)] = 2
    cls[(arr >= 5) & (arr <= 8)] = 3
    cls[arr >= 9] = 4
    return cls


def compute_metrics(rasters):
    """Menghitung metrik konsistensi spasial (IoU, Dice), kelas frekuensi, dan korelasi deforestasi."""
    f_landsat = rasters["landsat"]
    f_modis = rasters["modis"]
    deforest = rasters["deforest"]

    # Hitung kesepakatan dinamis dari raster frekuensi aktif agar 100% konsisten lintas versi ekspor
    agreement = build_agreement_map(f_landsat, f_modis)
    rasters["agreement_consistent"] = agreement

    l_burned = f_landsat >= 1
    m_burned = f_modis >= 1
    intersection = int(np.logical_and(l_burned, m_burned).sum())
    union = int(np.logical_or(l_burned, m_burned).sum())

    iou = intersection / union if union > 0 else 0.0
    dice = (2.0 * intersection) / (l_burned.sum() + m_burned.sum()) if (l_burned.sum() + m_burned.sum()) > 0 else 0.0

    cls_l = classify_frequency(f_landsat)
    cls_m = classify_frequency(f_modis)

    class_names = [
        "0 Tahun (Tidak)",
        "1 Tahun (Insidental)",
        "2-4 Tahun (Rendah-Sedang)",
        "5-8 Tahun (Sedang-Tinggi)",
        ">= 9 Tahun (Kronis)",
    ]
    df_freq = pd.DataFrame({
        "Kelas Frekuensi": class_names,
        "Piksel Landsat": [int(np.sum(cls_l == i)) for i in range(5)],
        "Luas Landsat (ha)": [float(np.sum(cls_l == i) * PIXEL_HA) for i in range(5)],
        "Piksel MODIS": [int(np.sum(cls_m == i)) for i in range(5)],
        "Luas MODIS (ha)": [float(np.sum(cls_m == i) * PIXEL_HA) for i in range(5)],
    })

    agr_names = [
        "Keduanya Tidak Terbakar",
        "Hanya Landsat Terbakar",
        "Hanya MODIS Terbakar",
        "Keduanya Sepakat Terbakar",
    ]
    df_agr = pd.DataFrame({
        "Kategori Kesepakatan": agr_names,
        "Piksel": [int(np.sum(agreement == i)) for i in range(4)],
        "Luas (ha)": [float(np.sum(agreement == i) * PIXEL_HA) for i in range(4)],
        "Persentase (%)": [float((np.sum(agreement == i) / agreement.size) * 100.0) for i in range(4)],
    })

    deforested = deforest >= 1
    recurrent_fire = np.logical_or(f_landsat >= 2, f_modis >= 2)
    defor_in_fire = int(np.logical_and(deforested, recurrent_fire).sum())
    pct_defor_fire = (defor_in_fire / deforested.sum()) * 100.0 if deforested.sum() > 0 else 0.0

    metrics_summary = {
        "l_burned_pixels": int(l_burned.sum()),
        "l_burned_ha": float(l_burned.sum() * PIXEL_HA),
        "m_burned_pixels": int(m_burned.sum()),
        "m_burned_ha": float(m_burned.sum() * PIXEL_HA),
        "only_l_pixels": int(np.sum(agreement == 1)),
        "only_l_ha": float(np.sum(agreement == 1) * PIXEL_HA),
        "only_m_pixels": int(np.sum(agreement == 2)),
        "only_m_ha": float(np.sum(agreement == 2) * PIXEL_HA),
        "intersection_pixels": intersection,
        "intersection_ha": float(intersection * PIXEL_HA),
        "union_pixels": union,
        "union_ha": float(union * PIXEL_HA),
        "iou": float(iou),
        "dice": float(dice),
        "total_defor_pixels": int(deforested.sum()),
        "total_defor_ha": float(deforested.sum() * PIXEL_HA),
        "defor_in_fire_pixels": defor_in_fire,
        "defor_in_fire_ha": float(defor_in_fire * PIXEL_HA),
        "pct_defor_in_fire": float(pct_defor_fire),
    }

    return metrics_summary, df_freq, df_agr, cls_l, cls_m


def _freq_cmap_and_norm():
    """Mengembalikan peta warna standar diskrit untuk peta frekuensi tahun terbakar."""
    cmap = mcolors.ListedColormap(["#2b83ba", "#ffffbf", "#fdae61", "#f46d43", "#d73027", "#67001f"])
    bounds = [0, 1, 2, 5, 9, 15, 26]
    norm = mcolors.BoundaryNorm(bounds, cmap.N)
    return cmap, norm


def _agr_cmap_and_norm():
    """Mengembalikan peta warna standar 4-kelas kesepakatan spasial."""
    cmap = mcolors.ListedColormap(["#1e293b", "#facc15", "#fb923c", "#dc2626"])
    bounds = [-0.5, 0.5, 1.5, 2.5, 3.5]
    norm = mcolors.BoundaryNorm(bounds, cmap.N)
    return cmap, norm


def plot_main_4panel(rasters, metrics, output_dir):
    """Menghasilkan peta komparasi 4-panel konsistensi spasial dan deforestasi."""
    f_landsat = rasters["landsat"]
    f_modis = rasters["modis"]
    agreement = rasters["agreement_consistent"]
    deforest = rasters["deforest"]

    fig, axes = plt.subplots(2, 2, figsize=(15, 17), dpi=180)
    plt.subplots_adjust(wspace=0.14, hspace=0.18)

    cmap_freq, norm_freq = _freq_cmap_and_norm()
    cmap_agr, norm_agr = _agr_cmap_and_norm()

    im0 = axes[0, 0].imshow(f_landsat, cmap=cmap_freq, norm=norm_freq)
    axes[0, 0].set_title("(A) Frekuensi Terbakar Landsat (30 m -> 250 m, Bebas Air)", fontsize=11.5, fontweight="bold")
    axes[0, 0].axis("off")
    cbar0 = plt.colorbar(im0, ax=axes[0, 0], orientation="horizontal", pad=0.03, fraction=0.045)
    cbar0.set_label("Jumlah Tahun Terbakar (2000-2024)", fontsize=9.5)

    im1 = axes[0, 1].imshow(f_modis, cmap=cmap_freq, norm=norm_freq)
    axes[0, 1].set_title("(B) Frekuensi Terbakar MODIS MCD64A1 (500 m -> 250 m)", fontsize=11.5, fontweight="bold")
    axes[0, 1].axis("off")
    cbar1 = plt.colorbar(im1, ax=axes[0, 1], orientation="horizontal", pad=0.03, fraction=0.045)
    cbar1.set_label("Jumlah Tahun Terbakar (2000-2024)", fontsize=9.5)

    im2 = axes[1, 0].imshow(agreement, cmap=cmap_agr, norm=norm_agr)
    axes[1, 0].set_title(
        f"(C) Kesepakatan Spasial (IoU: {metrics['iou']:.2%}, Dice: {metrics['dice']:.2%})",
        fontsize=11.5,
        fontweight="bold",
    )
    axes[1, 0].axis("off")
    cbar2 = plt.colorbar(im2, ax=axes[1, 0], orientation="horizontal", pad=0.03, fraction=0.045, ticks=[0, 1, 2, 3])
    cbar2.ax.set_xticklabels(["Tidak Terbakar", "Landsat Saja", "MODIS Saja", "Sepakat"], fontsize=9)

    cmap_def = plt.colormaps["YlOrRd"].resampled(23)
    cmap_def.set_under("#1e293b")
    im3 = axes[1, 1].imshow(deforest, cmap=cmap_def, vmin=1, vmax=23)
    axes[1, 1].set_title("(D) Kronologi Deforestasi Kanopi Pohon (Hansen GFC 2001-2023)", fontsize=11.5, fontweight="bold")
    axes[1, 1].axis("off")
    cbar3 = plt.colorbar(im3, ax=axes[1, 1], orientation="horizontal", pad=0.03, fraction=0.045)
    cbar3.set_label("Tahun Kehilangan Kanopi (1=2001, 15=2015, 23=2023)", fontsize=9.5)

    out_path = os.path.join(output_dir, "peta_komparasi_4panel.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Peta 4-panel tersimpan: {out_path}")


def plot_frequency_distribution(df_freq, output_dir):
    """Menghasilkan grafik distribusi luas kelas frekuensi lengkap beserta zoom zona terbakar."""
    labels = [
        "0 Tahun\n(Tidak)",
        "1 Tahun\n(Insidental)",
        "2-4 Tahun\n(Rendah-Sedang)",
        "5-8 Tahun\n(Sedang-Tinggi)",
        ">= 9 Tahun\n(Kronis)",
    ]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), dpi=180)
    plt.subplots_adjust(wspace=0.22)

    # Panel A: Seluruh 5 kelas (termasuk kelas 0)
    x_all = np.arange(len(labels))
    w = 0.36
    l_all = df_freq["Luas Landsat (ha)"].values / 1000.0
    m_all = df_freq["Luas MODIS (ha)"].values / 1000.0

    axes[0].bar(x_all - w / 2, l_all, width=w, label="Landsat (30 m -> 250 m)", color="#dc2626", alpha=0.9)
    axes[0].bar(x_all + w / 2, m_all, width=w, label="MODIS (500 m -> 250 m)", color="#f59e0b", alpha=0.9)
    axes[0].set_xticks(x_all)
    axes[0].set_xticklabels(labels, fontsize=8.5)
    axes[0].set_ylabel("Luas Area (Ribu Hektar)", fontsize=10, fontweight="bold")
    axes[0].set_title("(A) Distribusi Seluruh Grid Wilayah Studi (0 s.d. >= 9 Tahun)", fontsize=10.5, fontweight="bold")
    axes[0].set_ylim(0, max(l_all.max(), m_all.max()) * 1.15)
    axes[0].legend(frameon=True, fontsize=8.5)
    axes[0].grid(axis="y", linestyle="--", alpha=0.45)

    for i in range(len(labels)):
        axes[0].text(x_all[i] - w / 2, l_all[i] + 35, f"{l_all[i]:,.1f}", ha="center", va="bottom", fontsize=7.5)
        axes[0].text(x_all[i] + w / 2, m_all[i] + 35, f"{m_all[i]:,.1f}", ha="center", va="bottom", fontsize=7.5)

    # Panel B: Zoom khusus zona terbakar (Kelas 1 s.d. >= 9 tahun) agar perbandingan terbaca jelas
    x_burn = np.arange(4)
    l_burn = l_all[1:]
    m_burn = m_all[1:]

    axes[1].bar(x_burn - w / 2, l_burn, width=w, label="Landsat (30 m -> 250 m)", color="#dc2626", alpha=0.9)
    axes[1].bar(x_burn + w / 2, m_burn, width=w, label="MODIS (500 m -> 250 m)", color="#f59e0b", alpha=0.9)
    axes[1].set_xticks(x_burn)
    axes[1].set_xticklabels(labels[1:], fontsize=8.5)
    axes[1].set_ylabel("Luas Area Terbakar (Ribu Hektar)", fontsize=10, fontweight="bold")
    axes[1].set_title("(B) Fokus Zona Pernah Terbakar (F >= 1 Tahun)", fontsize=10.5, fontweight="bold")
    axes[1].set_ylim(0, max(l_burn.max(), m_burn.max()) * 1.18)
    axes[1].legend(frameon=True, fontsize=8.5)
    axes[1].grid(axis="y", linestyle="--", alpha=0.45)

    for i in range(4):
        axes[1].text(x_burn[i] - w / 2, l_burn[i] + 6, f"{l_burn[i]:,.1f}", ha="center", va="bottom", fontsize=8)
        axes[1].text(x_burn[i] + w / 2, m_burn[i] + 6, f"{m_burn[i]:,.1f}", ha="center", va="bottom", fontsize=8)

    fig.suptitle("Distribusi Luas Wilayah Berdasarkan Kelas Frekuensi Terbakar (2000-2024)", fontsize=12, fontweight="bold", y=0.99)
    out_path = os.path.join(output_dir, "distribusi_frekuensi_terbakar.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Grafik distribusi tersimpan: {out_path}")


def plot_deforestation_trend(deforest, output_dir):
    """Menghasilkan grafik batang kehilangan tutupan hutan tahunan Hansen GFC."""
    years = np.arange(2001, 2024)
    loss_ha = np.array([np.sum(deforest == (y - 2000)) * PIXEL_HA for y in years]) / 1000.0

    fig, ax = plt.subplots(figsize=(12, 5), dpi=180)
    ax.bar(years, loss_ha, color="#b2182b", alpha=0.88, edgecolor="#67001f")

    for y in [2002, 2006, 2009, 2014, 2015, 2019, 2023]:
        idx = y - 2001
        ax.annotate(
            "El Nino",
            (y, loss_ha[idx] + 4),
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
            color="#67001f",
            rotation=45,
        )

    ax.set_xticks(years)
    ax.set_xticklabels(years, rotation=45, fontsize=9)
    ax.set_ylim(0, loss_ha.max() * 1.22)
    ax.set_ylabel("Luas Deforestasi (Ribu Hektar)", fontsize=10.5, fontweight="bold")
    ax.set_title("Tren Kehilangan Tutupan Hutan Tahunan di Kabupaten Pulang Pisau (Hansen GFC 2001-2023)", fontsize=11.5, fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.5)

    out_path = os.path.join(output_dir, "tren_deforestasi_tahunan.png")
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Grafik deforestasi tersimpan: {out_path}")


def plot_pipeline_stages(rasters, output_dir):
    """Menghasilkan visualisasi tahapan proses citra tunggal Landsat dan MODIS (Sampel 2015)."""
    required_keys = ["tc_2015", "fc_2015", "nbr_2015", "mndwi_2015", "land_mask", "l_bin_2015"]
    if not all(k in rasters for k in required_keys):
        print("[INFO] Raster tahapan sampel 2015 belum lengkap, melewati plot tahapan pipeline.")
        return

    tc_rgb = cv2.cvtColor(rasters["tc_2015"], cv2.COLOR_BGR2RGB)
    fc_rgb = cv2.cvtColor(rasters["fc_2015"], cv2.COLOR_BGR2RGB)
    nbr = rasters["nbr_2015"]
    mndwi = rasters["mndwi_2015"]
    land = rasters["land_mask"]
    l_bin = rasters["l_bin_2015"]

    # Figure 1: Pipeline Landsat 6 Panel (2x3)
    fig, axes = plt.subplots(2, 3, figsize=(16, 13.5), dpi=180)
    plt.subplots_adjust(wspace=0.14, hspace=0.22)

    axes[0, 0].imshow(tc_rgb)
    axes[0, 0].set_title("(A) Tahap 1a: Komposit True Color (RGB)\nLandsat 8 OLI Kemarau 2015", fontsize=10.5, fontweight="bold")
    axes[0, 0].axis("off")

    axes[0, 1].imshow(fc_rgb)
    axes[0, 1].set_title("(B) Tahap 1b: False Color (SWIR2/NIR/Green)\nVegetasi=Hijau, Bekas Bakar=Cokelat/Gelap", fontsize=10.5, fontweight="bold")
    axes[0, 1].axis("off")

    cmap_nbr = plt.colormaps["RdYlGn"].copy()
    cmap_nbr.set_bad("#0f172a")
    im_nbr = axes[0, 2].imshow(np.ma.masked_invalid(nbr), cmap=cmap_nbr, vmin=-0.4, vmax=0.85)
    axes[0, 2].set_title("(C) Tahap 2a: Indeks Spektral NBR\nKriteria Bakar: NBR < 0.12 (Merah)", fontsize=10.5, fontweight="bold")
    axes[0, 2].axis("off")
    cbar_nbr = plt.colorbar(im_nbr, ax=axes[0, 2], orientation="horizontal", pad=0.03, fraction=0.045)
    cbar_nbr.set_label("Nilai NBR [-0.4 s.d. +0.85]", fontsize=8.5)

    cmap_mndwi = plt.colormaps["BrBG"].copy()
    cmap_mndwi.set_bad("#0f172a")
    im_mndwi = axes[1, 0].imshow(np.ma.masked_invalid(mndwi), cmap=cmap_mndwi, vmin=-0.6, vmax=0.6)
    axes[1, 0].set_title("(D) Tahap 2b: Indeks Air MNDWI\nDaratan < 0 (Cokelat) vs Air >= 0 (Biru-Hijau)", fontsize=10.5, fontweight="bold")
    axes[1, 0].axis("off")
    cbar_mndwi = plt.colorbar(im_mndwi, ax=axes[1, 0], orientation="horizontal", pad=0.03, fraction=0.045)
    cbar_mndwi.set_label("Nilai MNDWI [-0.6 s.d. +0.6]", fontsize=8.5)

    cmap_land = mcolors.ListedColormap(["#0284c7", "#334155"])
    axes[1, 1].imshow(land, cmap=cmap_land, vmin=0, vmax=1)
    axes[1, 1].set_title(
        f"(E) Tahap 3: Masker Daratan JRC GSW\nAir Permanen: {np.sum(land == 0):,} px | Daratan: {np.sum(land == 1):,} px",
        fontsize=10.5,
        fontweight="bold",
    )
    axes[1, 1].axis("off")
    axes[1, 1].legend(
        handles=[
            mpatches.Patch(color="#0284c7", label="Badan Air Permanen (0)"),
            mpatches.Patch(color="#334155", label="Daratan Murni (1)"),
        ],
        loc="lower right",
        fontsize=8,
        frameon=True,
    )

    cmap_lbin = mcolors.ListedColormap(["#1e293b", "#ef4444"])
    axes[1, 2].imshow(l_bin, cmap=cmap_lbin, vmin=0, vmax=1)
    burn_px = int(np.sum(l_bin == 1))
    axes[1, 2].set_title(
        f"(F) Tahap 4: Hasil Akhir Biner Landsat 2015\nTerbakar: {burn_px:,} px ({burn_px * PIXEL_HA:,.1f} ha)",
        fontsize=10.5,
        fontweight="bold",
    )
    axes[1, 2].axis("off")
    axes[1, 2].legend(
        handles=[
            mpatches.Patch(color="#1e293b", label="Aman / Tereliminasi (0)"),
            mpatches.Patch(color="#ef4444", label="Terbakar Valid (1)"),
        ],
        loc="lower right",
        fontsize=8,
        frameon=True,
    )

    fig.suptitle(
        "Visualisasi Tahap Demi Tahap Transformasi Satu Citra Landsat (Sampel Musim Kemarau 2015 - Grid 250 m)",
        fontsize=13,
        fontweight="bold",
        y=0.96,
    )
    out_l = os.path.join(output_dir, "pipeline_landsat_tahap_demi_tahap.png")
    fig.savefig(out_l, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Visualisasi pipeline Landsat tersimpan: {out_l}")

    # Figure 2: Pipeline MODIS Raw->Burned + Agreement 2015 + Uji Ablasi Filter Air Landsat
    if not all(k in rasters for k in ["m_raw_2015", "m_bin_2015", "agr_2015"]):
        return

    m_raw = rasters["m_raw_2015"]
    m_bin = rasters["m_bin_2015"]
    agr_2015 = rasters["agr_2015"]

    fig, axes = plt.subplots(2, 2, figsize=(15, 13), dpi=180)
    plt.subplots_adjust(wspace=0.18, hspace=0.25)

    # Panel A: MODIS Raw BurnDate DOY
    m_raw_masked = np.ma.masked_where((~np.isfinite(m_raw)) | (m_raw <= 0), m_raw)
    cmap_doy = plt.colormaps["plasma"].copy()
    cmap_doy.set_bad("#1e293b")
    im_doy = axes[0, 0].imshow(m_raw_masked, cmap=cmap_doy, vmin=180, vmax=365)
    raw_px = int(np.sum(np.isfinite(m_raw) & (m_raw > 0)))
    axes[0, 0].set_title(
        f"(A) MODIS 2015 Raw BurnDate (MCD64A1)\n{raw_px:,} px Aktif (DOY 183 s.d. 360 / Jul-Des)",
        fontsize=10.5,
        fontweight="bold",
    )
    axes[0, 0].axis("off")
    cbar_doy = plt.colorbar(im_doy, ax=axes[0, 0], orientation="horizontal", pad=0.03, fraction=0.045)
    cbar_doy.set_label("Julian Day of Year (183 = 2 Jul, 360 = 26 Des)", fontsize=8.5)

    # Panel B: MODIS Final Biner + Masking JRC
    cmap_mbin = mcolors.ListedColormap(["#1e293b", "#f97316"])
    axes[0, 1].imshow(m_bin, cmap=cmap_mbin, vmin=0, vmax=1)
    m_px = int(np.sum(m_bin == 1))
    axes[0, 1].set_title(
        f"(B) MODIS 2015 Biner Terbakar + Masker JRC\n{m_px:,} px ({m_px * PIXEL_HA:,.1f} ha, {raw_px - m_px} px air tersaring)",
        fontsize=10.5,
        fontweight="bold",
    )
    axes[0, 1].axis("off")
    axes[0, 1].legend(
        handles=[
            mpatches.Patch(color="#1e293b", label="Tidak Terbakar / Air (0)"),
            mpatches.Patch(color="#f97316", label="MODIS Terbakar Valid (1)"),
        ],
        loc="lower right",
        fontsize=8,
        frameon=True,
    )

    # Panel C: Agreement 2015
    cmap_agr, norm_agr = _agr_cmap_and_norm()
    im_a15 = axes[1, 0].imshow(agr_2015, cmap=cmap_agr, norm=norm_agr)
    axes[1, 0].set_title(
        "(C) Peta Kesepakatan Spasial Sampel 2015\nLandsat Saja: 1.543 | MODIS Saja: 30.353 | Sepakat: 573 px",
        fontsize=10.5,
        fontweight="bold",
    )
    axes[1, 0].axis("off")
    cbar_a15 = plt.colorbar(im_a15, ax=axes[1, 0], orientation="horizontal", pad=0.03, fraction=0.045, ticks=[0, 1, 2, 3])
    cbar_a15.ax.set_xticklabels(["Tidak", "Landsat Saja", "MODIS Saja", "Sepakat"], fontsize=8.5)

    # Panel D: Grafik Ablasi Penyaringan Bertahap Landsat 2015
    nbr_lt = nbr < 0.12
    c1 = int(np.sum(nbr_lt))
    c2 = int(np.sum(nbr_lt & (mndwi < 0.0)))
    c3 = int(np.sum(nbr_lt & (mndwi < 0.0) & (land == 1)))
    c4 = int(np.sum(l_bin == 1))

    steps = [
        "1. Hanya NBR < 0.12\n(Tanpa Filter Air)",
        "2. + MNDWI < 0.0\n(Buang Air Terbuka)",
        "3. + JRC LandMask == 1\n(Buang Tepi Sungai)",
        "4. + SWIR2 > 0.08\n(Final Tervalidasi)",
    ]
    counts = [c1, c2, c3, c4]
    y_pos = np.arange(len(steps))
    bar_colors = ["#94a3b8", "#38bdf8", "#fb923c", "#dc2626"]

    axes[1, 1].barh(y_pos, counts, color=bar_colors, edgecolor="#0f172a", height=0.55)
    axes[1, 1].invert_yaxis()
    axes[1, 1].set_yticks(y_pos)
    axes[1, 1].set_yticklabels(steps, fontsize=9)
    axes[1, 1].set_xlabel("Jumlah Piksel Terjaring (Grid 250 m)", fontsize=9.5, fontweight="bold")
    axes[1, 1].set_title("(D) Uji Ablasi Penyaringan False Positive Badan Air (2015)", fontsize=10.5, fontweight="bold")
    axes[1, 1].set_xlim(0, max(counts) * 1.45)
    axes[1, 1].grid(axis="x", linestyle="--", alpha=0.5)

    for i, cnt in enumerate(counts):
        axes[1, 1].text(cnt + 450, y_pos[i], f"{cnt:,} px ({cnt * PIXEL_HA:,.0f} ha)", va="center", fontsize=8.5, fontweight="bold")

    fig.suptitle(
        "Transformasi Citra MODIS MCD64A1 dan Evaluasi Penyaringan Bertahap (Sampel Tahun 2015)",
        fontsize=12.5,
        fontweight="bold",
        y=0.96,
    )
    out_m = os.path.join(output_dir, "pipeline_modis_dan_ablasi.png")
    fig.savefig(out_m, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Visualisasi pipeline MODIS & ablasi tersimpan: {out_m}")


def plot_metrics_comparison(rasters, metrics, output_dir):
    """Menghasilkan figur analisis komparatif metrik Landsat vs MODIS dan zoom resolusi."""
    f_landsat = rasters["landsat"]
    f_modis = rasters["modis"]
    agreement = rasters["agreement_consistent"]

    # Figure A: Analisis 4-Panel Metrik Kuantitatif & Ruang Spektral
    fig, axes = plt.subplots(2, 2, figsize=(15, 11.5), dpi=180)
    plt.subplots_adjust(wspace=0.25, hspace=0.32)

    # Panel A: Ruang Fitur Spektral (MNDWI vs NBR) dari sampel 2015
    if all(k in rasters for k in ["nbr_2015", "mndwi_2015", "ndvi_2015", "land_mask", "l_bin_2015"]):
        nbr = rasters["nbr_2015"]
        mndwi = rasters["mndwi_2015"]
        ndvi = rasters["ndvi_2015"]
        land = rasters["land_mask"]
        l_bin = rasters["l_bin_2015"]

        rng = np.random.default_rng(42)
        valid_mask = np.isfinite(nbr) & np.isfinite(mndwi) & np.isfinite(ndvi)

        pts_burn = np.argwhere(valid_mask & (l_bin == 1))
        pts_veg = np.argwhere(valid_mask & (land == 1) & (l_bin == 0) & (ndvi > 0.65))
        pts_wat = np.argwhere(valid_mask & (land == 0))

        def sample_coords(pts, max_n):
            if len(pts) <= max_n:
                return pts
            idx = rng.choice(len(pts), size=max_n, replace=False)
            return pts[idx]

        sb = sample_coords(pts_burn, 1500)
        sv = sample_coords(pts_veg, 2000)
        sw = sample_coords(pts_wat, 2000)

        axes[0, 0].axvspan(-1.0, 0.0, ymin=0.0, ymax=(0.12 - (-0.8)) / (1.0 - (-0.8)), color="#fee2e2", alpha=0.55, label="Kuadran Bakar (MNDWI<0, NBR<0.12)")
        axes[0, 0].scatter(mndwi[sv[:, 0], sv[:, 1]], nbr[sv[:, 0], sv[:, 1]], s=6, c="#16a34a", alpha=0.35, label="Vegetasi Alami")
        axes[0, 0].scatter(mndwi[sw[:, 0], sw[:, 1]], nbr[sw[:, 0], sw[:, 1]], s=6, c="#0284c7", alpha=0.35, label="Badan Air JRC")
        axes[0, 0].scatter(mndwi[sb[:, 0], sb[:, 1]], nbr[sb[:, 0], sb[:, 1]], s=8, c="#dc2626", alpha=0.65, label="Area Terbakar Valid")
        axes[0, 0].axhline(0.12, color="#991b1b", linestyle="--", linewidth=1.2)
        axes[0, 0].axvline(0.0, color="#1e3a8a", linestyle="--", linewidth=1.2)
        axes[0, 0].set_xlim(-0.85, 0.85)
        axes[0, 0].set_ylim(-0.8, 1.0)
        axes[0, 0].set_xlabel("Indeks Air Termodifikasi (MNDWI)", fontsize=9.5, fontweight="bold")
        axes[0, 0].set_ylabel("Normalized Burn Ratio (NBR)", fontsize=9.5, fontweight="bold")
        axes[0, 0].set_title("(A) Pemisahan Ruang Spektral (MNDWI vs. NBR, Sampel 2015)", fontsize=10.5, fontweight="bold")
        axes[0, 0].legend(loc="upper right", fontsize=7.5, frameon=True)
        axes[0, 0].grid(True, linestyle=":", alpha=0.5)

    # Panel B: Komposisi Himpunan Spasial (Intersection vs Union)
    cat_labels = [
        "Total Landsat\n(F >= 1)",
        "Total MODIS\n(F >= 1)",
        "Union Area\n(A U B)",
        "Sepakat / TP\n(A n B)",
        "Hanya Landsat\n(MODIS Omission)",
        "Hanya MODIS\n(Landsat Omission)",
    ]
    cat_ha = np.array([
        metrics["l_burned_ha"],
        metrics["m_burned_ha"],
        metrics["union_ha"],
        metrics["intersection_ha"],
        metrics["only_l_ha"],
        metrics["only_m_ha"],
    ]) / 1000.0
    cat_colors = ["#ef4444", "#f97316", "#64748b", "#10b981", "#eab308", "#fb923c"]

    y_cat = np.arange(len(cat_labels))
    axes[0, 1].barh(y_cat, cat_ha, color=cat_colors, edgecolor="#0f172a", height=0.58)
    axes[0, 1].invert_yaxis()
    axes[0, 1].set_yticks(y_cat)
    axes[0, 1].set_yticklabels(cat_labels, fontsize=8.5)
    axes[0, 1].set_xlabel("Luas Wilayah (Ribu Hektar)", fontsize=9.5, fontweight="bold")
    axes[0, 1].set_title(
        f"(B) Dekomposisi Luas Himpunan Spasial (2000-2024)\nIoU = {metrics['iou']:.2%} | Dice = {metrics['dice']:.2%}",
        fontsize=10.5,
        fontweight="bold",
    )
    axes[0, 1].set_xlim(0, cat_ha.max() * 1.24)
    axes[0, 1].grid(axis="x", linestyle="--", alpha=0.5)
    for i, val in enumerate(cat_ha):
        axes[0, 1].text(val + 12, y_cat[i], f"{val:,.1f} ribu ha", va="center", fontsize=8, fontweight="bold")

    # Panel C: Profil Transek Spasial Melintang Barat-Timur (Baris 625)
    row_idx = int(np.argmax(np.sum((f_landsat >= 2) & (f_modis >= 2), axis=1)))
    dist_km = np.arange(f_landsat.shape[1]) * (PIXEL_SIZE_M / 1000.0)
    axes[1, 0].plot(dist_km, f_landsat[row_idx, :], color="#dc2626", linewidth=1.6, label="Landsat (30 m -> 250 m)")
    axes[1, 0].plot(dist_km, f_modis[row_idx, :], color="#f59e0b", linewidth=1.6, linestyle="--", label="MODIS (500 m -> 250 m)")
    axes[1, 0].fill_between(dist_km, 0, f_landsat[row_idx, :], color="#dc2626", alpha=0.14)
    axes[1, 0].set_xlabel("Jarak Penampang Barat ke Timur (km)", fontsize=9.5, fontweight="bold")
    axes[1, 0].set_ylabel("Frekuensi Terbakar (Tahun)", fontsize=9.5, fontweight="bold")
    axes[1, 0].set_title(f"(C) Profil Transek Melintang Kubah Gambut (Baris Raster: {row_idx})", fontsize=10.5, fontweight="bold")
    axes[1, 0].legend(loc="upper left", fontsize=8.5, frameon=True)
    axes[1, 0].grid(True, linestyle=":", alpha=0.5)

    # Panel D: Rasio Perbandingan Konsistensi & Kategori Persentase Wilayah
    agr_labels = ["Tidak Terbakar\n(Mutual Absence)", "Hanya Landsat\n(MODIS Omission)", "Hanya MODIS\n(Landsat Omission)", "Sepakat\n(Mutual Agree)"]
    agr_pct = [
        (np.sum(agreement == 0) / agreement.size) * 100.0,
        (np.sum(agreement == 1) / agreement.size) * 100.0,
        (np.sum(agreement == 2) / agreement.size) * 100.0,
        (np.sum(agreement == 3) / agreement.size) * 100.0,
    ]
    agr_px = [int(np.sum(agreement == i)) for i in range(4)]
    x_a = np.arange(4)
    colors_a = ["#334155", "#facc15", "#fb923c", "#dc2626"]
    axes[1, 1].bar(x_a, agr_pct, color=colors_a, edgecolor="#0f172a", width=0.55)
    axes[1, 1].set_xticks(x_a)
    axes[1, 1].set_xticklabels(agr_labels, fontsize=8.5)
    axes[1, 1].set_ylabel("Proporsi Terhadap Total Grid (%)", fontsize=9.5, fontweight="bold")
    axes[1, 1].set_title("(D) Proporsi Matriks Kesepakatan Spasial (Total 466.320 Piksel)", fontsize=10.5, fontweight="bold")
    axes[1, 1].set_ylim(0, max(agr_pct) * 1.18)
    axes[1, 1].grid(axis="y", linestyle="--", alpha=0.5)
    for i, (pct, px) in enumerate(zip(agr_pct, agr_px)):
        axes[1, 1].text(x_a[i], pct + 1.5, f"{pct:.2f}%\n({px:,} px)", ha="center", va="bottom", fontsize=7.8, fontweight="bold")

    fig.suptitle(
        "Evaluasi Metrik Konsistensi Spasial dan Pemisahan Spektral: Landsat vs. MODIS (2000-2024)",
        fontsize=12.5,
        fontweight="bold",
        y=0.97,
    )
    out_cmp = os.path.join(output_dir, "perbandingan_metrik_landsat_modis.png")
    fig.savefig(out_cmp, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Grafik perbandingan metrik tersimpan: {out_cmp}")

    # Figure B: Zoom Spasial Detail (50 km x 50 km) Efek Resolusi 30m vs 500m
    r0, r1, c0, c1 = 550, 750, 150, 350
    sub_l = f_landsat[r0:r1, c0:c1]
    sub_m = f_modis[r0:r1, c0:c1]
    sub_a = agreement[r0:r1, c0:c1]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.8), dpi=180)
    plt.subplots_adjust(wspace=0.14)

    cmap_freq, norm_freq = _freq_cmap_and_norm()
    cmap_agr, norm_agr = _agr_cmap_and_norm()
    local_row = row_idx - r0

    im_zl = axes[0].imshow(sub_l, cmap=cmap_freq, norm=norm_freq)
    if 0 <= local_row < (r1 - r0):
        axes[0].axhline(local_row, color="#ffffff", linestyle="--", linewidth=1.2, label=f"Garis Transek (baris {row_idx})")
        axes[0].legend(loc="lower right", fontsize=7.5, frameon=True)
    axes[0].set_title("(A) Zoom Frekuensi Landsat\nKetajaman Tepi Kanal & Lahan Gambut", fontsize=10.5, fontweight="bold")
    axes[0].set_xlabel("Kolom Grid 250 m (150..350 = 50 km)", fontsize=8.5)
    axes[0].set_ylabel("Baris Grid 250 m (550..750 = 50 km)", fontsize=8.5)
    cbar_zl = plt.colorbar(im_zl, ax=axes[0], orientation="horizontal", pad=0.14, fraction=0.05)
    cbar_zl.set_label("Frekuensi Terbakar (Tahun)", fontsize=8.5)

    im_zm = axes[1].imshow(sub_m, cmap=cmap_freq, norm=norm_freq)
    if 0 <= local_row < (r1 - r0):
        axes[1].axhline(local_row, color="#ffffff", linestyle="--", linewidth=1.2)
    axes[1].set_title("(B) Zoom Frekuensi MODIS\nEfek Blok & Perataan Spasial 500 m", fontsize=10.5, fontweight="bold")
    axes[1].set_xlabel("Kolom Grid 250 m (150..350 = 50 km)", fontsize=8.5)
    axes[1].set_yticks([])
    cbar_zm = plt.colorbar(im_zm, ax=axes[1], orientation="horizontal", pad=0.14, fraction=0.05)
    cbar_zm.set_label("Frekuensi Terbakar (Tahun)", fontsize=8.5)

    im_za = axes[2].imshow(sub_a, cmap=cmap_agr, norm=norm_agr)
    if 0 <= local_row < (r1 - r0):
        axes[2].axhline(local_row, color="#ffffff", linestyle="--", linewidth=1.2)
    axes[2].set_title("(C) Zoom Kesepakatan Spasial\nIrisan Sepakat vs Omission Error", fontsize=10.5, fontweight="bold")
    axes[2].set_xlabel("Kolom Grid 250 m (150..350 = 50 km)", fontsize=8.5)
    axes[2].set_yticks([])
    cbar_za = plt.colorbar(im_za, ax=axes[2], orientation="horizontal", pad=0.14, fraction=0.05, ticks=[0, 1, 2, 3])
    cbar_za.ax.set_xticklabels(["Tidak", "L Saja", "M Saja", "Sepakat"], fontsize=8)

    fig.suptitle(
        "Komparasi Detail Efek Resolusi Spasial Landsat (30 m) vs MODIS (500 m) pada Zona Kubah Gambut (50 x 50 km)",
        fontsize=12,
        fontweight="bold",
        y=0.99,
    )
    out_zoom = os.path.join(output_dir, "zoom_resolusi_landsat_vs_modis.png")
    fig.savefig(out_zoom, bbox_inches="tight")
    plt.close(fig)
    print(f"    [INFO] Peta zoom resolusi tersimpan: {out_zoom}")


def generate_plots(rasters, metrics, df_freq, output_dir):
    """Membangkitkan seluruh grafik publikasi ke direktori output."""
    os.makedirs(output_dir, exist_ok=True)
    print("[INFO] Membuat visualisasi grafik publikasi...")
    plot_main_4panel(rasters, metrics, output_dir)
    plot_frequency_distribution(df_freq, output_dir)
    plot_deforestation_trend(rasters["deforest"], output_dir)
    plot_pipeline_stages(rasters, output_dir)
    plot_metrics_comparison(rasters, metrics, output_dir)


def main():
    print("=" * 80)
    print("ANALISIS PENGOLAHAN CITRA DIGITAL (PCD) - KABUPATEN PULANG PISAU")
    print("Kelompok: Roufiel Hadi (241524028) & Amalia Khoerina (241524003) - D4 TI POLBAN")
    print("=" * 80)

    dataset_dir = get_base_dir()
    current_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(current_dir, "output")

    rasters = load_dataset(dataset_dir)
    metrics, df_freq, df_agr, _, _ = compute_metrics(rasters)

    print("\n" + "=" * 40 + " RINGKASAN METRIK KONSISTENSI SPASIAL " + "=" * 40)
    print(f"Total Piksel Landsat Terbakar (F >= 1): {metrics['l_burned_pixels']:,} ({metrics['l_burned_ha']:,.1f} ha)")
    print(f"Total Piksel MODIS Terbakar (F >= 1)  : {metrics['m_burned_pixels']:,} ({metrics['m_burned_ha']:,.1f} ha)")
    print(f"Irisan (Keduanya Sepakat Terbakar)    : {metrics['intersection_pixels']:,} ({metrics['intersection_ha']:,.1f} ha)")
    print(f"Gabungan (Union)                      : {metrics['union_pixels']:,} ({metrics['union_ha']:,.1f} ha)")
    print(f"-> IoU (Jaccard Index)               : {metrics['iou']:.4f} ({metrics['iou'] * 100:.2f}%)")
    print(f"-> Dice Similarity Coefficient       : {metrics['dice']:.4f} ({metrics['dice'] * 100:.2f}%)")

    print("\n" + "=" * 40 + " KORELASI DENGAN DEFORESTASI HANSEN GFC " + "=" * 40)
    print(f"Total Luas Deforestasi (2001-2023)    : {metrics['total_defor_pixels']:,} piksel ({metrics['total_defor_ha']:,.1f} ha)")
    print(f"Deforestasi di Area Kebakaran Berulang: {metrics['defor_in_fire_pixels']:,} piksel ({metrics['defor_in_fire_ha']:,.1f} ha)")
    print(f"-> Persentase Deforestasi Akibat Karhutla Berulang: {metrics['pct_defor_in_fire']:.2f}%")

    print("\n" + "=" * 40 + " DISTRIBUSI KELAS FREKUENSI TERBAKAR " + "=" * 40)
    print(df_freq.to_string(index=False))

    print("\n" + "=" * 40 + " MATRIKS KESEPAKATAN SPASIAL (AGREEMENT) " + "=" * 40)
    print(df_agr.to_string(index=False))

    csv_path = os.path.join(output_dir, "ringkasan_metrik_pcd.csv")
    df_freq.to_csv(csv_path, index=False)
    print(f"\n[INFO] Ringkasan metrik disimpan ke: {csv_path}")

    generate_plots(rasters, metrics, df_freq, output_dir)
    print("\n[SUCCESS] Eksekusi pipeline PCD selesai.")


if __name__ == "__main__":
    main()
