# Sources, changes and reuse

This package preserves the following third-party terms. No blanket licence replaces them. The authors' code, original tables and documentation require a separate licence decision before publication.

| Component | Origin and credit | Changes and conditions |
|---|---|---|
| Landsat 7, 8, 9 Collection 2 T1 L2 | [USGS](https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC08_C02_T1_L2) | Public domain. Seasonal composites, screening, indices and aggregation. Data courtesy of USGS. |
| BurnDate and QA | [NASA LP DAAC MCD64A1.061](https://doi.org/10.5067/MODIS/MCD64A1.061), [terms](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD64A1) | Unrestricted redistribution. Filtered monthly values aggregated to seasonal and yearly labels. Access through Microsoft Planetary Computer and Earth Engine. |
| Land eligibility | [EC JRC/Google, Global Surface Water v1.4](https://developers.google.com/earth-engine/datasets/catalog/JRC_GSW1_4_GlobalSurfaceWater) | Source: EC JRC/Google. Maximum extent used as an exclusion mask. J.-F. Pekel, A. Cottam, N. Gorelick and A. S. Belward, High-resolution mapping of global surface water and its long-term changes, Nature 540, 418–422 (2016). https://doi.org/10.1038/nature20584 |
| Study polygon | [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [relation 16179714](https://www.openstreetmap.org/relation/16179714) | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). GeoJSON and the boundary embedded in the Earth Engine script retain these terms. Preserve attribution and applicable share-alike duties. Extraction date unknown. SHA256SUMS identifies the exact file. |
| 2019 interpretation | [David Gaveau et al., 2019 burned area map for Indonesia using Sentinel-2 data](https://doi.org/10.5281/zenodo.4551243), [paper](https://doi.org/10.5194/essd-13-5353-2021) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Selected 30 points, exported coordinates and original labels, matched to grid cells. No field interviews. |
| Sentinel-2 L2A | [Copernicus Sentinel data](https://dataspace.copernicus.eu/terms-and-conditions) | Contains modified Copernicus Sentinel data (2019). Subsets, band composites and annotated comparisons. Keep credit. No endorsement implied. |
| Hansen Global Forest Change v1.11 | [Hansen et al.](https://doi.org/10.1126/science.1244693), [data terms](https://developers.google.com/earth-engine/datasets/catalog/UMD_hansen_global_forest_change_2023_v1_11) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cropped 00N 110E tile, three layers. Historical release retained to reproduce the published analysis window through 2022. |

The 2019 reference DOI belongs to the upstream dataset. It is not the DOI of this package. Do not infer individual fire causes or field-verified events from agreement metrics.
