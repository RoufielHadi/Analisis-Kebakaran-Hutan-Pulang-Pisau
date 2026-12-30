"""Reproduce matched-window scores and 600 dpi figures for both manuscripts."""

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd
import rasterio as rio

from analisis_raster import FOLDER, OUT, RAW, agreement, read_grid

DEST = OUT / 'jiki'


def compare_windows():
    results = []
    for grid in ('native', '250'):
        data, _, _, _ = read_grid(FOLDER / 'merged', grid)
        paired = np.isfinite(data['L']) & np.isfinite(data['M']) & np.isfinite(data['full'])
        for key in ('M', 'full'):
            stats = agreement(data['L'] >= .5, data[key] == 1, paired)
            results.append(dict(grid=grid, window=key, **stats))
    pd.DataFrame(results).to_csv(DEST / 'matched_windows.csv', index=False)


def examples(lang):
    sites = pd.read_csv(OUT / '250/reference_sites_2019.csv').set_index('ID')
    titles = ['Jul', 'Oct', 'Ref.', 'MODIS', 'Landsat']
    fig, axes = plt.subplots(3, 5, figsize=(2.82, 2.18), layout='constrained')
    for line, site in zip(axes, [437, 468, 534]):
        row = sites.loc[site]
        for ax, date in zip(line[:2], [row.early, row.late]):
            channels = []
            for band in ['swir22', 'nir08', 'swir16']:
                path = next((RAW / 's2_sites').glob(f'{site}_*_{int(date)}_*_{band}.tif'))
                with rio.open(path) as src:
                    channels.append(src.read(1).astype(float))
            ax.imshow(np.clip(np.stack(channels, axis=-1) / 4500, 0, 1))
            ax.add_patch(Rectangle((12, 12), 6, 6, fill=False, ec='red', lw=.8))
        line[0].set_ylabel(str(site), fontsize=7)
        ref = row.Reference == 'YES'
        for ax, state in zip(line[2:], [ref, row.M == 1, row.L >= .5]):
            ax.set_facecolor('#f3cc93' if state else '#dbe5e7')
            ax.text(.5, .5, '+' if state else '−', ha='center', va='center', fontsize=10)
            ax.set_box_aspect(1)
            if state != ref:
                for spine in ax.spines.values():
                    spine.set_color('red')
        for ax in line:
            ax.set_xticks([])
            ax.set_yticks([])
    for ax, name in zip(axes[0], titles):
        ax.set_title(name, fontsize=7)
    fig.savefig(DEST / f'cases_{lang}.png', dpi=600)
    plt.close(fig)


def trend(lang):
    fig, axes = plt.subplots(2, 1, figsize=(2.8, 2.8), sharex=True, layout='constrained')
    for grid, label, color in [('native', 'MODIS', '#185c6b'), ('250', '250 m', '#b54e28')]:
        annual = pd.read_csv(OUT / grid / 'annual.csv')
        cells = pd.read_csv(OUT / 'ringkasan_grid.csv', dtype={'grid': str}).set_index('grid').loc[grid, 'cells'].iloc[0]
        for ax, values in zip(axes, [annual.iou, annual.valid * 100 / cells]):
            ax.plot(annual.year, values, '.-', color=color, lw=1, ms=3, label=label)
            ax.tick_params(labelsize=7)
    for ax in axes:
        ax.axvspan(2022.7, 2023.3, color='.88')
        ax.grid(axis='y', alpha=.3)
    axes[0].legend(frameon=False, fontsize=7)
    axes[0].set_ylabel('IoU', fontsize=8)
    axes[1].set_ylabel('Valid (%)', fontsize=8)
    axes[1].set_xticks([2001, 2007, 2013, 2019, 2024])
    fig.savefig(DEST / f'trend_{lang}.png', dpi=600)
    plt.close(fig)


if __name__ == '__main__':
    DEST.mkdir(exist_ok=True)
    for language in ['id', 'en']:
        examples(language)
        trend(language)
    compare_windows()
