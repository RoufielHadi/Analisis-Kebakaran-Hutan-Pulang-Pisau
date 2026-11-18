/**
 * Pipeline Google Earth Engine
 * Judul: Analisis Frekuensi Area Terbakar Berulang dan Konsistensi Spasial Multi-Sensor (Landsat vs MODIS)
 * Wilayah Studi: Kabupaten Pulang Pisau, Provinsi Kalimantan Tengah (Periode 2000-2024)
 * Peneliti: Roufiel Hadi (241524028) dan Amalia Khoerina (241524003)
 * Program Studi: D4 Teknik Informatika, Politeknik Negeri Bandung
 */

// ==============================================================================
// 1. BATAS ADMINISTRASI WILAYAH STUDI & PROYEKSI GRID
// ==============================================================================
var admin2 = ee.FeatureCollection("FAO/GAUL/2015/level2");
var pulangPisau = admin2.filter(ee.Filter.and(
  ee.Filter.eq('ADM1_NAME', 'Kalimantan Tengah'),
  ee.Filter.eq('ADM2_NAME', 'Pulang Pisau')
));

var fallbackCoords = ee.Geometry.Polygon([
  [[113.45, -1.70], [114.65, -1.70], [114.65, -3.65], [113.45, -3.65]]
]);
var aoi = ee.Algorithms.If(pulangPisau.geometry().coordinates().length(), pulangPisau.geometry(), fallbackCoords);
aoi = ee.Geometry(aoi);

Map.centerObject(aoi, 9);
Map.setOptions('HYBRID');

// Grid analisis terpadu 250 meter (Harmonisasi resolusi 30m Landsat dan 500m MODIS)
var targetProjection = ee.Projection('EPSG:3857').atScale(250);

// ==============================================================================
// 2. MASKING BADAN AIR PERMANEN (JRC GLOBAL SURFACE WATER)
// ==============================================================================
// Mengeliminasi perairan terbuka permanen (Laut Jawa, Teluk Sebangau, Sungai Kahayan, Sungai Sebangau)
var gsw = ee.Image("JRC/GSW1_4/GlobalSurfaceWater");
var permanentWater = gsw.select('max_extent').eq(1);
var landMask = permanentWater.not().clip(aoi);

// ==============================================================================
// 3. PEMROSESAN CITRA MENTAH & DETEKSI TAHUNAN MODIS (MCD64A1 500m, 2000-2024)
// ==============================================================================
var modisCol = ee.ImageCollection("MODIS/061/MCD64A1")
  .filterBounds(aoi)
  .filterDate('2000-01-01', '2024-12-31');

var years = ee.List.sequence(2000, 2024);

var modisAnnualList = years.map(function(yr) {
  var start = ee.Date.fromYMD(yr, 1, 1);
  var end = ee.Date.fromYMD(yr, 12, 31);
  var annual = modisCol.filterDate(start, end).select('BurnDate');
  
  // Menggunakan unmask(0) untuk memastikan tahun dengan liputan parsial (seperti 2000) tetap konsisten
  var maxBurn = annual.max().unmask(0);
  var burned = maxBurn.gt(0).and(landMask).rename('burned_modis').clip(aoi);
  return burned.toByte().set('year', yr);
});

var modisAnnualCol = ee.ImageCollection.fromImages(modisAnnualList);
var modisFrequency = modisAnnualCol.sum()
  .toByte()
  .reproject(targetProjection)
  .rename('modis_frequency')
  .clip(aoi);

// ==============================================================================
// 4. PEMROSESAN CITRA MENTAH & DETEKSI TAHUNAN LANDSAT (30m, 2000-2024)
// ==============================================================================
function maskLandsatSR(img) {
  var qa = img.select('QA_PIXEL');
  var mask = qa.bitwiseAnd(1 << 3).eq(0).and(qa.bitwiseAnd(1 << 4).eq(0));
  return img.updateMask(mask);
}

var landsatAnnualList = years.map(function(yr) {
  var start = ee.Date.fromYMD(yr, 7, 1);
  var end = ee.Date.fromYMD(yr, 11, 30);
  
  var yrNum = ee.Number(yr);
  var l7 = ee.ImageCollection("LANDSAT/LE07/C02/T1_L2").filterBounds(aoi).filterDate(start, end).map(maskLandsatSR);
  var l8 = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2").filterBounds(aoi).filterDate(start, end).map(maskLandsatSR);
  var l9 = ee.ImageCollection("LANDSAT/LC09/C02/T1_L2").filterBounds(aoi).filterDate(start, end).map(maskLandsatSR);
  
  var rawComp = ee.Algorithms.If(
    yrNum.lt(2013),
    l7.median().select(['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B7'], ['green', 'red', 'nir', 'swir1', 'swir2']),
    l8.merge(l9).median().select(['SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7'], ['green', 'red', 'nir', 'swir1', 'swir2'])
  );
  var comp = ee.Image(rawComp).multiply(0.0000275).add(-0.2);
  
  // Indeks spektral deteksi kebakaran dan eliminasi air
  var nbr = comp.normalizedDifference(['nir', 'swir2']);
  var mndwi = comp.normalizedDifference(['green', 'swir1']);
  
  // Aturan klasifikasi kebakaran gambut:
  // 1. NBR < 0.12 (penurunan drastis biomassa & peningkatan pantulan termal arang)
  // 2. SWIR-2 > 0.08 (membedakan tanah/arang kering dari badan air)
  // 3. MNDWI < 0.0 (mengeliminasi piksel air terbuka)
  // 4. Terletak pada daratan (landMask JRC)
  var isBurned = nbr.lt(0.12)
    .and(comp.select('swir2').gt(0.08))
    .and(mndwi.lt(0.0))
    .and(landMask)
    .unmask(0)
    .rename('burned_landsat')
    .clip(aoi);
    
  return isBurned.toByte().set('year', yr);
});

var landsatAnnualCol = ee.ImageCollection.fromImages(landsatAnnualList);
var landsatFrequency = landsatAnnualCol.sum()
  .toByte()
  .reproject(targetProjection)
  .rename('landsat_frequency')
  .clip(aoi);

// ==============================================================================
// 5. TAHAPAN INFERENSI DETAIL UNTUK TAHUN SAMPEL (DEFAULT: 2015, MEGA EL NINO)
// ==============================================================================
var sampleYear = 2015;
var sampleStart = ee.Date.fromYMD(sampleYear, 7, 1);
var sampleEnd = ee.Date.fromYMD(sampleYear, 11, 30);

var sampleL8 = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
  .filterBounds(aoi)
  .filterDate(sampleStart, sampleEnd)
  .map(maskLandsatSR);

var sampleComp = sampleL8.median().select(
  ['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7'],
  ['blue', 'green', 'red', 'nir', 'swir1', 'swir2']
).multiply(0.0000275).add(-0.2).clip(aoi);

// Indeks Spektral Tahap 2
var sampleNbr = sampleComp.normalizedDifference(['nir', 'swir2']).rename('nbr');
var sampleMndwi = sampleComp.normalizedDifference(['green', 'swir1']).rename('mndwi');
var sampleNdvi = sampleComp.normalizedDifference(['nir', 'red']).rename('ndvi');

// Hasil Biner Tahap 4
var sampleBurnedLandsat = sampleNbr.lt(0.12)
  .and(sampleComp.select('swir2').gt(0.08))
  .and(sampleMndwi.lt(0.0))
  .and(landMask)
  .toByte()
  .reproject(targetProjection)
  .rename('burned_landsat_sample')
  .clip(aoi);

// Visualisasi False Color (SWIR-2 / NIR / Green) & True Color (Red / Green / Blue)
var sampleFalseColor = sampleComp.select(['swir2', 'nir', 'green'])
  .visualize({min: 0.0, max: 0.4, gamma: 1.2})
  .reproject(targetProjection)
  .clip(aoi);

var sampleTrueColor = sampleComp.select(['red', 'green', 'blue'])
  .visualize({min: 0.0, max: 0.3, gamma: 1.2})
  .reproject(targetProjection)
  .clip(aoi);

// Data Mentah & Biner MODIS Tahun Sampel
var sampleModisRaw = modisCol.filterDate(ee.Date.fromYMD(sampleYear, 1, 1), ee.Date.fromYMD(sampleYear, 12, 31))
  .select('BurnDate').max().unmask(0)
  .reproject(targetProjection)
  .clip(aoi);

var sampleBurnedModis = sampleModisRaw.gt(0)
  .and(landMask)
  .toByte()
  .reproject(targetProjection)
  .rename('burned_modis_sample')
  .clip(aoi);

// Kesepakatan Spasial Tahun Sampel (Agreement 4 Kelas)
var sampleAgreement = ee.Image(0)
  .where(sampleBurnedLandsat.eq(1).and(sampleBurnedModis.eq(0)), 1)
  .where(sampleBurnedLandsat.eq(0).and(sampleBurnedModis.eq(1)), 2)
  .where(sampleBurnedLandsat.eq(1).and(sampleBurnedModis.eq(1)), 3)
  .toByte()
  .reproject(targetProjection)
  .clip(aoi)
  .rename('sample_spatial_agreement');

// ==============================================================================
// 6. PEMBUATAN MULTI-BAND STACK 25 TAHUN (2000-2024)
// ==============================================================================
// Setiap stack menyimpan 25 band (year_2000 s/d year_2024) dalam 1 berkas GeoTIFF

var firstYearLandsat = ee.Image(landsatAnnualCol.filter(ee.Filter.eq('year', 2000)).first())
  .select(['burned_landsat'], ['year_2000']);
var landsatStack25Year = ee.Image(ee.List.sequence(2001, 2024).iterate(function(yr, acc) {
  var yrNum = ee.Number(yr);
  var img = ee.Image(landsatAnnualCol.filter(ee.Filter.eq('year', yrNum)).first());
  var bName = ee.String('year_').cat(yrNum.format('%d'));
  return ee.Image(acc).addBands(img.select(['burned_landsat'], [bName]));
}, firstYearLandsat)).toByte().reproject(targetProjection).clip(aoi);

var firstYearModis = ee.Image(modisAnnualCol.filter(ee.Filter.eq('year', 2000)).first())
  .select(['burned_modis'], ['year_2000']);
var modisStack25Year = ee.Image(ee.List.sequence(2001, 2024).iterate(function(yr, acc) {
  var yrNum = ee.Number(yr);
  var img = ee.Image(modisAnnualCol.filter(ee.Filter.eq('year', yrNum)).first());
  var bName = ee.String('year_').cat(yrNum.format('%d'));
  return ee.Image(acc).addBands(img.select(['burned_modis'], [bName]));
}, firstYearModis)).toByte().reproject(targetProjection).clip(aoi);

// ==============================================================================
// 7. EVALUASI KONSISTENSI SPASIAL KUMULATIF & METRIK IoU / DICE
// ==============================================================================
var landsatEverBurned = landsatFrequency.gte(1);
var modisEverBurned = modisFrequency.gte(1);

// Matriks Kesepakatan Spasial:
// 0: Keduanya tidak terbakar (Mutual Absence)
// 1: Hanya Landsat terbakar (MODIS Omission)
// 2: Hanya MODIS terbakar (Landsat Omission)
// 3: Keduanya sepakat terbakar (Mutual Agreement)
var agreementMap = ee.Image(0)
  .where(landsatEverBurned.eq(1).and(modisEverBurned.eq(0)), 1)
  .where(landsatEverBurned.eq(0).and(modisEverBurned.eq(1)), 2)
  .where(landsatEverBurned.eq(1).and(modisEverBurned.eq(1)), 3)
  .toByte()
  .reproject(targetProjection)
  .clip(aoi)
  .rename('spatial_agreement');

var intersection = landsatEverBurned.and(modisEverBurned).rename('intersection');
var union = landsatEverBurned.or(modisEverBurned).rename('union');

var statsIntersection = intersection.multiply(ee.Image.pixelArea()).reduceRegion({
  reducer: ee.Reducer.sum(), geometry: aoi, scale: 250, maxPixels: 1e10
}).get('intersection');

var statsUnion = union.multiply(ee.Image.pixelArea()).reduceRegion({
  reducer: ee.Reducer.sum(), geometry: aoi, scale: 250, maxPixels: 1e10
}).get('union');

print('Luas Kesepakatan Spasial (m2):', statsIntersection);
print('Luas Gabungan Area Terbakar (m2):', statsUnion);

// ==============================================================================
// 8. KORELASI DENGAN DEFORESTASI HANSEN GFC (2001-2023)
// ==============================================================================
var gfc = ee.Image("UMD/hansen/global_forest_change_2023_v1_11").clip(aoi);
var lossYear = gfc.select('lossyear')
  .toByte()
  .reproject(targetProjection)
  .clip(aoi);

// ==============================================================================
// 9. VISUALISASI LAPISAN PETA INTERAKTIF GEE
// ==============================================================================
var freqVis = {
  min: 0,
  max: 12,
  palette: ['#2b83ba', '#ffffbf', '#fdae61', '#f46d43', '#d73027', '#67001f']
};

var agreementVis = {
  min: 0,
  max: 3,
  palette: ['#252525', '#fee08b', '#fdae61', '#d73027']
};

Map.addLayer(sampleTrueColor, {}, '1. Landsat 2015 Komposit True Color (RGB)', false);
Map.addLayer(sampleFalseColor, {}, '2. Landsat 2015 Komposit False Color (SWIR2/NIR/Green)', false);
Map.addLayer(sampleNbr, {min: -0.2, max: 0.6, palette: ['#67001f', '#d73027', '#fdae61', '#ffffbf', '#2b83ba']}, '3. Landsat 2015 Indeks NBR', false);
Map.addLayer(sampleMndwi, {min: -0.5, max: 0.5, palette: ['brown', 'white', 'blue']}, '4. Landsat 2015 Indeks MNDWI', false);
Map.addLayer(sampleNdvi, {min: 0.0, max: 0.8, palette: ['#ffffe5', '#78c679', '#004529']}, '5. Landsat 2015 Indeks NDVI', false);
Map.addLayer(landMask.selfMask(), {palette: ['#38bdf8']}, '6. Masker Daratan Bebas Air (JRC GSW)', false);
Map.addLayer(sampleBurnedLandsat.selfMask(), {palette: ['#ef4444']}, '7. Landsat 2015 Biner Terbakar', false);
Map.addLayer(sampleBurnedModis.selfMask(), {palette: ['#f97316']}, '8. MODIS 2015 Biner Terbakar', false);
Map.addLayer(sampleAgreement, agreementVis, '9. Kesepakatan Spasial 2015 (4 Kelas)', false);
Map.addLayer(landsatFrequency, freqVis, '10. Frekuensi Terbakar Landsat (2000-2024)', true);
Map.addLayer(modisFrequency, freqVis, '11. Frekuensi Terbakar MODIS (2000-2024)', false);
Map.addLayer(agreementMap, agreementVis, '12. Peta Kesepakatan Spasial Kumulatif (2000-2024)', false);
Map.addLayer(lossYear.selfMask(), {min: 1, max: 23, palette: ['yellow', 'orange', 'red']}, '13. Kronologi Deforestasi Hansen (2001-2023)', false);

var outline = ee.Image().byte().paint({featureCollection: pulangPisau, color: 1, width: 2});
Map.addLayer(outline, {palette: ['#ffffff']}, 'Batas Administrasi Pulang Pisau');

// ==============================================================================
// 10. EKSPOR DATASET INFERENSI LENGKAP KE GOOGLE DRIVE (Folder: Tubes_PCD_Pulang_Pisau)
// ==============================================================================

// --- KELOMPOK A: Tahapan Inferensi Citra Landsat (Tahun Sampel 2015) ---
Export.image.toDrive({
  image: sampleTrueColor,
  description: 'Landsat_2015_Tahap1_Komposit_TrueColor',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleFalseColor,
  description: 'Landsat_2015_Tahap1_Komposit_FalseColor',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleNbr.toFloat().reproject(targetProjection),
  description: 'Landsat_2015_Tahap2_Indeks_NBR',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleMndwi.toFloat().reproject(targetProjection),
  description: 'Landsat_2015_Tahap2_Indeks_MNDWI',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleNdvi.toFloat().reproject(targetProjection),
  description: 'Landsat_2015_Tahap2_Indeks_NDVI',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: landMask.toByte().reproject(targetProjection),
  description: 'Lingkungan_Tahap3_Masker_Daratan_JRC',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleBurnedLandsat,
  description: 'Landsat_2015_Tahap4_Biner_Terbakar',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

// --- KELOMPOK B: Tahapan Inferensi Citra MODIS (Tahun Sampel 2015) ---
Export.image.toDrive({
  image: sampleModisRaw.toFloat(),
  description: 'MODIS_2015_Tahap1_Raw_BurnDate',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleBurnedModis,
  description: 'MODIS_2015_Tahap4_Biner_Terbakar',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: sampleAgreement,
  description: 'Agreement_2015_Tahap5_Kesepakatan_Spasial',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

// --- KELOMPOK C: Multi-Band Stack Deteksi Biner 25 Tahun (2000-2024) ---
Export.image.toDrive({
  image: landsatStack25Year,
  description: 'Landsat_Stack_Biner_2000_2024',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: modisStack25Year,
  description: 'MODIS_Stack_Biner_2000_2024',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

// --- KELOMPOK D: Produk Akumulasi Frekuensi & Kesepakatan Spasial Akhir ---
Export.image.toDrive({
  image: landsatFrequency,
  description: 'Frekuensi_Terbakar_Landsat_2000_2024',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: modisFrequency,
  description: 'Frekuensi_Terbakar_MODIS_2000_2024',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: agreementMap,
  description: 'Spatial_Agreement_Landsat_MODIS_Pulang_Pisau',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

Export.image.toDrive({
  image: lossYear,
  description: 'Kronologi_Deforestasi_Hansen_Pulang_Pisau',
  folder: 'Tubes_PCD_Pulang_Pisau',
  scale: 250,
  region: aoi,
  maxPixels: 1e9,
  crs: 'EPSG:4326'
});

// --- KELOMPOK E: Perulangan Ekspor Otomatis 25 Berkas Tahunan Terpisah (Opsional) ---
// Hapus tanda komentar (/* ... */) jika membutuhkan 25 berkas .tif terpisah per tahun (2000-2024).
/*
for (var y = 2000; y <= 2024; y++) {
  (function(yr) {
    var lImg = ee.Image(landsatAnnualCol.filter(ee.Filter.eq('year', yr)).first())
      .toByte().reproject(targetProjection);
    Export.image.toDrive({
      image: lImg,
      description: 'Landsat_Biner_' + yr,
      folder: 'Tubes_PCD_Pulang_Pisau/Tahunan_Landsat',
      scale: 250,
      region: aoi,
      maxPixels: 1e9,
      crs: 'EPSG:4326'
    });

    var mImg = ee.Image(modisAnnualCol.filter(ee.Filter.eq('year', yr)).first())
      .toByte().reproject(targetProjection);
    Export.image.toDrive({
      image: mImg,
      description: 'MODIS_Biner_' + yr,
      folder: 'Tubes_PCD_Pulang_Pisau/Tahunan_MODIS',
      scale: 250,
      region: aoi,
      maxPixels: 1e9,
      crs: 'EPSG:4326'
    });
  })(y);
}
*/
