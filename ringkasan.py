"""Pemeriksaan konsistensi hasil dan gambar untuk analisis dua grid."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent/'output/v2'
GRIDS = {'native': ('MODIS asli', '#155e75'), '250': ('250 m', '#bd4b21')}


def verify(a, s, h):
    for df in (a, s):
        total = df[['neither', 'only_L', 'only_M', 'both']].sum(axis=1)
        if not (total == df.valid).all():
            raise ValueError('Jumlah tabulasi tidak sama dengan domain valid')
        if not np.allclose(df.dice, 2*df.iou/(1+df.iou), equal_nan=True):
            raise ValueError('Identitas Dice dan IoU gagal')
        if not df.iou[df.valid == df.neither].isna().all():
            raise ValueError('IoU pada gabungan kosong harus NaN')
    if len(a) not in (20, 24) or list(a.year) != list(range(2001, 2001+len(a))) or len(s) != (99 if len(a) == 24 else 66):
        raise ValueError('Periksa kelengkapan tahun dan skenario')
    losses = h.pivot(index='year', columns='zone', values='loss_ha')
    if (not np.allclose(losses.L+losses.M-losses.both, losses.union)
            or not np.allclose(losses.union+losses.outside, losses['all'])):
        raise ValueError('Neraca luas kehilangan Hansen tidak sesuai')


def summarize(out=OUT):
    """Bentuk satu tabel untuk tiap ambang frekuensi dan ringkasan temporal."""
    rows, scenarios, losses = [], [], []
    for grid in GRIDS:
        folder = out/grid
        a = pd.read_csv(folder/'annual.csv')
        s = pd.read_csv(folder/'sensitivity.csv')
        h = pd.read_csv(folder/'hansen.csv')
        domain = json.loads((folder/'domain.json').read_text())
        verify(a, s, h)
        scenarios.append(s.assign(grid=grid))
        losses.append(h[h.year == 2016].rename(columns={'loss_ha':'loss_2016_ha'})
                      .drop(columns='year').assign(grid=grid))
        for rec in domain['recurrence']:
            item = s[(s.scenario == 'L_M_0.5') & (s.minimum == domain['min_valid']) & (s.F == rec['k'])].iloc[0]
            if item.both != rec['per_product'] or rec['same_years'] > item.both:
                raise ValueError('Periksa frekuensi tahun bersama')
            rows.append(dict(grid=grid, minimum=domain['min_valid'], F=rec['k'], cells=domain['cells'], valid=int(item.valid),
                             valid_pct=100*item.valid/domain['cells'], only_L=int(item.only_L),
                             only_M=int(item.only_M), both=int(item.both), neither=int(item.neither),
                             shared_years=rec['same_years'], iou=item.iou, dice=item.dice,
                             median_annual=a.iou.median(), defined_years=a.iou.count()))
    summary = pd.DataFrame(rows)
    summary.to_csv(out/'ringkasan_grid.csv', index=False)
    pd.concat(scenarios).to_csv(out/'skenario_grid.csv', index=False)
    pd.concat(losses).to_csv(out/'hansen_grid.csv', index=False)
    return summary


def temporal_plot(out=OUT):
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.4), sharex=True, layout='constrained')
    fig.suptitle('Kesepakatan dan cakupan pengamatan di Pulang Pisau', fontsize=16, weight='bold')
    for grid, (title, color) in GRIDS.items():
        a = pd.read_csv(out/grid/'annual.csv')
        n = json.loads((out/grid/'domain.json').read_text())['cells']
        for ax, values in zip(axes, [a.iou, 100*a.valid/n]):
            ax.plot(a.year, values, color=color, label=title, lw=1.8, marker='o', ms=4)
    for ax in axes:
        ax.grid(axis='y', color='#d6e2e7')
        ax.spines[['right', 'top']].set_visible(False)
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel('IoU tahunan')
    axes[0].legend(ncol=2, frameon=False)
    axes[1].set_ylabel('Sel valid bersama (%)')
    axes[1].set_xticks(a.year, labels=a.year, rotation=55)
    axes[1].set_ylim(0, 100)
    axes[1].set_xlabel('Juli–November, tahun pengamatan')
    fig.savefig(out/'kesepakatan_tahunan.png', dpi=200)
    plt.close(fig)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--end-year', type=int, choices=[2020, 2024], default=2024)
    dest = OUT if parser.parse_args().end_year == 2024 else OUT/'sementara_2001_2020'
    print(summarize(dest).to_string(index=False))
    temporal_plot(dest)
