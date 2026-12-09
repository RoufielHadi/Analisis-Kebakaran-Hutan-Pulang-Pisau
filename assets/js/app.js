/**
 * SISTEM ANALISIS FREKUENSI KARHUTLA & KONSISTENSI SPASIAL MULTI-SENSOR
 * Kabupaten Pulang Pisau, Kalimantan Tengah (Periode 2000–2024)
 * Tugas Besar PCD — Roufiel Hadi (241524028) & Amalia Khoerina (241524003) - D4 TI POLBAN
 */

// ==============================================================================
// 1. INISIALISASI PETA LEAFLET & BASEMAPS PUBLIK BEBAS ERROR
// ==============================================================================
const PULANG_PISAU_CENTER = [-2.67, 114.12];
const map = L.map('map', {
  center: PULANG_PISAU_CENTER,
  zoom: 9,
  minZoom: 7,
  maxZoom: 16
});

// Basemaps publik terverifikasi (bebas kunci API dan aman dari blokir CORS)
const esriSatellite = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
  attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics',
  maxZoom: 18
}).addTo(map);

const cartoDark = L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
  attribution: '&copy; OpenStreetMap &copy; CARTO',
  maxZoom: 18
});

const cartoLight = L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
  attribution: '&copy; OpenStreetMap &copy; CARTO',
  maxZoom: 18
});

const osmStandard = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '&copy; OpenStreetMap contributors',
  maxZoom: 18
});

L.control.layers({
  "Esri World Imagery (Satelit)": esriSatellite,
  "CartoDB Dark Matter (Gelap)": cartoDark,
  "CartoDB Positron (Terang)": cartoLight,
  "OpenStreetMap (Jalan & Batas)": osmStandard
}, null, { position: 'topleft' }).addTo(map);

// ==============================================================================
// 1B. ELEMEN KARTOGRAFIS AKADEMIK: SKALA PETA & PANAH UTARA
// ==============================================================================
// Menambahkan skala grafis metrik di pojok kiri bawah (di atas bilah status)
L.control.scale({
  position: 'bottomleft',
  metric: true,
  imperial: false,
  maxWidth: 160
}).addTo(map);

// Kontrol kustom panah utara di pojok kiri atas agar tidak bertumpuk dengan inspektor piksel
const NorthArrowControl = L.Control.extend({
  options: { position: 'topleft' },
  onAdd: function () {
    const container = L.DomUtil.create('div', 'map-north-arrow leaflet-control');
    container.setAttribute('aria-label', 'Arah Utara Peta');
    container.title = 'Arah Utara';
    container.innerHTML = `
      <span class="north-label">U</span>
      <svg width="18" height="24" viewBox="0 0 18 24" aria-hidden="true">
        <polygon points="9,1 16,22 9,17" fill="#8c3b2a" stroke="#1f1d1a" stroke-width="1" />
        <polygon points="9,1 2,22 9,17" fill="#fbfaf7" stroke="#1f1d1a" stroke-width="1" />
      </svg>
    `;
    return container;
  }
});
map.addControl(new NorthArrowControl());

// ==============================================================================
// 2. BATAS GEOSPASIAL PRESI RASTER & SUMBER OVERLAY CITRA (250m)
// ==============================================================================
// Koordinat Bounding Box presisi berdasarkan header GeoTIFF
// North: -1.6978159, South: -3.6516516, West: 113.4482372, East: 114.6519797
const RASTER_BOUNDS = [
  [-3.6516516, 113.4482372], // South-West
  [-1.6978159, 114.6519797]  // North-East
];
const RASTER_ROWS = 870;
const RASTER_COLS = 536;

const OVERLAY_SOURCES = {
  agreement: 'assets/raster/overlay_spatial_agreement.png',
  landsat: 'assets/raster/overlay_landsat_frequency.png',
  modis: 'assets/raster/overlay_modis_frequency.png',
  deforest: 'assets/raster/overlay_deforestation.png',
  falsecolor: 'assets/raster/overlay_landsat_falsecolor.png',
  truecolor: 'assets/raster/overlay_landsat_truecolor.png',
  burned2015: 'assets/raster/overlay_burned_2015.png',
  water: 'assets/raster/overlay_water_mask.png'
};

let currentOverlayKey = 'agreement';
let activeOverlay = null;
let currentOpacity = 0.85;

// Mengganti lapisan raster overlay aktif di atas peta dan memperbarui legendanya
function setRasterOverlay(key) {
  if (activeOverlay) {
    map.removeLayer(activeOverlay);
  }
  currentOverlayKey = key;
  const src = OVERLAY_SOURCES[key];
  if (src) {
    activeOverlay = L.imageOverlay(src, RASTER_BOUNDS, {
      opacity: currentOpacity,
      interactive: false
    }).addTo(map);
  }
  updateLegend(key);
}

// Inisialisasi Overlay Utama
setRasterOverlay('agreement');

// ==============================================================================
// 3. BATAS ADMINISTRASI KABUPATEN PULANG PISAU (GEOJSON VEKTOR)
// ==============================================================================
let boundaryLayer = null;
fetch('data/pulang_pisau.geojson')
  .then(res => res.json())
  .then(geojson => {
    boundaryLayer = L.geoJSON(geojson, {
      style: {
        color: '#ffffff',
        weight: 1.8,
        dashArray: '4, 4',
        fillColor: '#38bdf8',
        fillOpacity: 0.03
      }
    }).addTo(map);
  })
  .catch(err => console.warn('Batas administrasi GeoJSON fallback:', err));

// ==============================================================================
// 4. KONTROL EVENT UI (LAPISAN, TRANSPARANSI, BOUNDARY)
// ==============================================================================
document.getElementById('layerSelect').addEventListener('change', (e) => {
  setRasterOverlay(e.target.value);
});

document.getElementById('opacitySlider').addEventListener('input', (e) => {
  const val = parseInt(e.target.value);
  currentOpacity = val / 100.0;
  document.getElementById('opacityVal').innerText = `${val}%`;
  if (activeOverlay) {
    activeOverlay.setOpacity(currentOpacity);
  }
});

document.getElementById('boundaryToggle').addEventListener('change', (e) => {
  if (boundaryLayer) {
    if (e.target.checked) {
      map.addLayer(boundaryLayer);
    } else {
      map.removeLayer(boundaryLayer);
    }
  }
});

// ==============================================================================
// 5. UPDATE LEGENDA PETA INTERAKTIF
// ==============================================================================
// Menyusun daftar simbol warna dan keterangan sesuai lapisan raster yang dipilih
function updateLegend(key) {
  const title = document.getElementById('legendTitle');
  const body = document.getElementById('legendContent');

  if (key === 'agreement') {
    title.innerText = 'Peta Kesepakatan Spasial (Multi-Sensor)';
    // TODO: Angka 135.518 ha di bawah ini masih berasal dari run lama; perbarui setelah sinkronisasi data terbaru.
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#d73027"></div> Keduanya Sepakat Terbakar (135.518 ha)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#fee08b"></div> Hanya Landsat Terbakar (Landsat 30m)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#fdae61"></div> Hanya MODIS Terbakar (MODIS 500m)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#252525"></div> Keduanya Tidak Terbakar</div>
    `;
  } else if (key === 'landsat' || key === 'modis') {
    const isLandsat = key === 'landsat';
    title.innerText = isLandsat ? 'Frekuensi Terbakar Landsat (2000–2024)' : 'Frekuensi Terbakar MODIS (2000–2024)';
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#67001f"></div> ≥ 15 Tahun (Sangat Kronis)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#d73027"></div> 9–14 Tahun (Kronis / Tinggi)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#f46d43"></div> 5–8 Tahun (Sedang–Tinggi)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#fdae61"></div> 2–4 Tahun (Rendah–Sedang)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#ffffbf"></div> 1 Tahun (Insidental)</div>
    `;
  } else if (key === 'deforest') {
    title.innerText = 'Kronologi Deforestasi Hansen GFC (2001–2023)';
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#fee391"></div> Deforestasi Awal (2001–2008)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#fe9929"></div> Deforestasi Menengah (2009–2014)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#cc4c02"></div> Deforestasi Masif 2015–2016 (El Niño)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#67001f"></div> Deforestasi Terkini (2017–2023)</div>
    `;
  } else if (key === 'falsecolor') {
    title.innerText = 'Landsat 2015 Komposit False Color (SWIR2/NIR/Green)';
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#7f1d1d"></div> Cokelat Kemerahan: Arang / Area Terbakar</div>
      <div class="legend-row"><div class="legend-chip" style="background:#15803d"></div> Hijau Terang: Kanopi Vegetasi Sehat</div>
      <div class="legend-row"><div class="legend-chip" style="background:#0f172a"></div> Gelap / Hitam: Air atau Tanah Lembap</div>
    `;
  } else if (key === 'truecolor') {
    title.innerText = 'Landsat 2015 Komposit True Color (RGB Alami)';
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#166534"></div> Hijau: Hutan Kanopi Alami</div>
      <div class="legend-row"><div class="legend-chip" style="background:#78350f"></div> Cokelat: Lahan Terbuka / Bekas Bakar</div>
    `;
  } else if (key === 'burned2015') {
    title.innerText = 'Hasil Deteksi Biner Landsat 2015 (Mega El Niño)';
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#ef4444"></div> Area Terbakar 2015 (Validasi PCD)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#334155"></div> Tidak Terbakar / Lolos Kriteria</div>
    `;
  } else if (key === 'water') {
    title.innerText = 'Masker Badan Air JRC (Global Surface Water)';
    body.innerHTML = `
      <div class="legend-row"><div class="legend-chip" style="background:#2694db"></div> Badan Air Permanen (Laut & Sungai Kahayan)</div>
      <div class="legend-row"><div class="legend-chip" style="background:#10b981"></div> Daratan Murni (Zona Analisis Karhutla)</div>
    `;
  }
}

// ==============================================================================
// 6. OFF-SCREEN CANVAS UNTUK INSPEKSI PIKSEL PRESISI 100% DINAMIS
// ==============================================================================
// Memuat data matriks raster riil melalui kanvas tersembunyi
const canvasFires = document.createElement('canvas');
const ctxFires = canvasFires.getContext('2d', { willReadFrequently: true });
let firesLoaded = false;
const imgFires = new Image();
imgFires.src = 'assets/raster/pixel_data_fires.png';
imgFires.onload = () => {
  canvasFires.width = imgFires.naturalWidth;
  canvasFires.height = imgFires.naturalHeight;
  ctxFires.drawImage(imgFires, 0, 0);
  firesLoaded = true;
};

const canvasEnv = document.createElement('canvas');
const ctxEnv = canvasEnv.getContext('2d', { willReadFrequently: true });
let envLoaded = false;
const imgEnv = new Image();
imgEnv.src = 'assets/raster/pixel_data_env.png';
imgEnv.onload = () => {
  canvasEnv.width = imgEnv.naturalWidth;
  canvasEnv.height = imgEnv.naturalHeight;
  ctxEnv.drawImage(imgEnv, 0, 0);
  envLoaded = true;
};

// Mengelompokkan nilai frekuensi tahunan (jumlah tahun terbakar) ke kelas deskriptif
function classifyFreqLabel(freq) {
  if (freq === 0) return 'Tidak Terbakar';
  if (freq === 1) return 'Insidental (1 thn)';
  if (freq <= 4) return 'Rendah–Sedang (2–4 thn)';
  if (freq <= 8) return 'Sedang–Tinggi (5–8 thn)';
  if (freq <= 14) return 'Kronis (9–14 thn)';
  return 'Sangat Kronis (≥15 thn)';
}

// Event Klik Peta: Analisis Nilai Piksel Matriks Raster 250m
map.on('click', (e) => {
  const lat = e.latlng.lat;
  const lng = e.latlng.lng;
  const card = document.getElementById('inspectorCard');
  const body = document.getElementById('inspectorBody');

  const south = RASTER_BOUNDS[0][0];
  const west = RASTER_BOUNDS[0][1];
  const north = RASTER_BOUNDS[1][0];
  const east = RASTER_BOUNDS[1][1];

  if (lat >= south && lat <= north && lng >= west && lng <= east) {
    const col = Math.floor(((lng - west) / (east - west)) * RASTER_COLS);
    const row = Math.floor(((north - lat) / (north - south)) * RASTER_ROWS);

    if (col >= 0 && col < RASTER_COLS && row >= 0 && row < RASTER_ROWS && firesLoaded && envLoaded) {
      const pF = ctxFires.getImageData(col, row, 1, 1).data;
      const pE = ctxEnv.getImageData(col, row, 1, 1).data;

      // Decoding nilai piksel empiris
      const fl = pF[0];     // Red: Frekuensi Landsat (0-25)
      const fm = pF[1];     // Green: Frekuensi MODIS (0-14)
      const agr = pF[2];    // Blue: Agreement (0-3)

      const defor = pE[0];  // Red: Deforestasi lossyear (0-23)
      const water = pE[1];  // Green: Water Mask (0=Water, 1=Land)
      const b2015 = pE[2];  // Blue: Landsat 2015 burned (0 atau 1)

      card.style.display = 'block';

      // Jika lokasi klik adalah badan air permanen
      if (water === 0) {
        body.innerHTML = `
          <div class="inspect-metric-row"><span>Koordinat Lintang:</span> <strong>${lat.toFixed(5)}°</strong></div>
          <div class="inspect-metric-row"><span>Koordinat Bujur:</span> <strong>${lng.toFixed(5)}°</strong></div>
          <div class="inspect-metric-row"><span>Indeks Sel Raster:</span> <strong>Baris ${row}, Kolom ${col}</strong></div>
          <div class="inspect-metric-row"><span>Klasifikasi Fisiografis:</span> <span class="badge-tag badge-water">Badan Perairan (Laut / Sungai)</span></div>
          <div class="inspect-metric-row"><span>Status Spektral:</span> <strong>Tereliminasi oleh Masker Air JRC</strong></div>
          <div class="inspect-metric-row"><span>Riwayat Terbakar:</span> <span class="badge-tag badge-safe">0 Tahun (Validasi Air Bersih)</span></div>
          <p class="inspector-note">Piksel ini berada di perairan (Laut Jawa / muara / Sungai Kahayan) dan berhasil dieksklusi dari deteksi api secara akurat.</p>
        `;
        return;
      }

      // Format teks kesepakatan
      let agrText = 'Keduanya Tidak Terbakar';
      let agrClass = 'badge-safe';
      if (agr === 3) {
        agrText = 'Keduanya Sepakat Terbakar (Mutual Agreement)';
        agrClass = 'badge-burn';
      } else if (agr === 1) {
        agrText = 'Hanya Landsat Terbakar (MODIS Omission)';
        agrClass = 'badge-burn';
      } else if (agr === 2) {
        agrText = 'Hanya MODIS Terbakar (Landsat Omission)';
        agrClass = 'badge-burn';
      }

      // Format teks deforestasi
      let deforText = 'Kanopi Pohon Terjaga';
      if (defor > 0) {
        deforText = `Terdeforestasi pada Tahun ${2000 + defor}`;
      }

      body.innerHTML = `
        <div class="inspect-metric-row"><span>Koordinat Titik:</span> <strong>${lat.toFixed(5)}°, ${lng.toFixed(5)}°</strong></div>
        <div class="inspect-metric-row"><span>Indeks Matriks (250m):</span> <strong>Baris ${row}, Kolom ${col}</strong></div>
        <div class="inspect-metric-row"><span>Zona Fisiografis:</span> <span class="badge-tag badge-land">Daratan / Ekosistem Gambut</span></div>
        <div class="inspect-metric-row"><span>Frekuensi Landsat:</span> <strong>${fl} Tahun</strong> <span class="badge-tag ${fl > 0 ? 'badge-burn' : 'badge-safe'}">${classifyFreqLabel(fl)}</span></div>
        <div class="inspect-metric-row"><span>Frekuensi MODIS:</span> <strong>${fm} Tahun</strong> <span class="badge-tag ${fm > 0 ? 'badge-burn' : 'badge-safe'}">${classifyFreqLabel(fm)}</span></div>
        <div class="inspect-metric-row"><span>Kesepakatan Spasial:</span> <span class="badge-tag ${agrClass}">${agrText}</span></div>
        <div class="inspect-metric-row"><span>Deforestasi Hansen:</span> <strong>${deforText}</strong></div>
        <div class="inspect-metric-row"><span>Krisis El Niño 2015:</span> <strong>${b2015 === 1 ? '<span class="inspector-highlight">Terbakar (Validasi 2015)</span>' : 'Tidak Terbakar'}</strong></div>
      `;
    }
  } else {
    card.style.display = 'block';
    body.innerHTML = `
      <div class="inspect-metric-row"><span>Koordinat Titik:</span> <strong>${lat.toFixed(4)}°, ${lng.toFixed(4)}°</strong></div>
      <p class="inspector-warn">Titik ini berada di luar batas grid analisis raster Kabupaten Pulang Pisau.</p>
    `;
  }
});

// Menutup panel inspektor piksel saat tombol tutup ditekan
function closeInspector() {
  document.getElementById('inspectorCard').style.display = 'none';
}

// Status Bar Koordinat Mouse
const mouseCoords = document.getElementById('mouseCoords');
map.on('mousemove', (e) => {
  mouseCoords.innerText = `Lat: ${e.latlng.lat.toFixed(4)}, Lon: ${e.latlng.lng.toFixed(4)}`;
});

// ==============================================================================
// 7. GRAFIK ANALITIK CHART.JS (DATA RUNTUN WAKTU TAHUNAN 2001–2024)
// ==============================================================================
let burnedChart = null;
let consistencyChart = null;
let timelineData = [];

fetch('data/time_series.json')
  .then(res => res.json())
  .then(data => {
    timelineData = data.timeline;
    initCharts(timelineData);
  })
  .catch(err => console.warn('Gagal memuat time_series.json:', err));

// Membangun dua grafik deret waktu Chart.js dengan palet terang untuk latar krem
function initCharts(timeline) {
  const years = timeline.map(d => d.year);
  const landsatHa = timeline.map(d => d.landsat_burned_ha / 1000.0);
  const modisHa = timeline.map(d => d.modis_burned_ha / 1000.0);
  const iouVals = timeline.map(d => d.iou);
  const diceVals = timeline.map(d => d.dice);

  const fontSans = "'Source Sans 3', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
  const textDark = '#1f1d1a';
  const tickColor = '#524d45';
  const gridColor = '#e2ddd2';

  // Chart 1: Kurva Luas Terbakar Tahunan (aksen #8c3b2a untuk Landsat, abu hangat #a89f91 untuk MODIS)
  const ctxBurned = document.getElementById('burnedAreaChart').getContext('2d');
  burnedChart = new Chart(ctxBurned, {
    type: 'bar',
    data: {
      labels: years,
      datasets: [
        {
          label: 'Landsat (Ribu ha)',
          data: landsatHa,
          backgroundColor: '#8c3b2a',
          borderRadius: 0
        },
        {
          label: 'MODIS (Ribu ha)',
          data: modisHa,
          backgroundColor: '#a89f91',
          borderRadius: 0
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: {
            color: textDark,
            boxWidth: 10,
            font: { size: 10.5, family: fontSans, weight: '600' }
          }
        },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ${ctx.raw.toFixed(1)} ribu ha`
          }
        }
      },
      scales: {
        x: {
          ticks: { color: tickColor, font: { size: 9.5, family: fontSans } },
          grid: { display: false },
          border: { color: '#cbc4b5' }
        },
        y: {
          ticks: { color: tickColor, font: { size: 9.5, family: fontSans } },
          grid: { color: gridColor },
          border: { color: '#cbc4b5' }
        }
      }
    }
  });

  // Chart 2: Kurva Konsistensi Spasial Tahunan (IoU & Dice pada latar terang)
  const ctxCons = document.getElementById('consistencyChart').getContext('2d');
  consistencyChart = new Chart(ctxCons, {
    type: 'line',
    data: {
      labels: years,
      datasets: [
        {
          label: 'IoU (Jaccard)',
          data: iouVals,
          borderColor: '#8c3b2a',
          backgroundColor: '#8c3b2a',
          borderWidth: 1.8,
          pointRadius: 2,
          tension: 0.2
        },
        {
          label: 'Dice Coeff',
          data: diceVals,
          borderColor: '#524d45',
          backgroundColor: '#524d45',
          borderWidth: 1.6,
          borderDash: [4, 3],
          pointRadius: 2,
          tension: 0.2
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: {
            color: textDark,
            boxWidth: 12,
            font: { size: 10.5, family: fontSans, weight: '600' }
          }
        }
      },
      scales: {
        x: {
          ticks: { color: tickColor, font: { size: 9.5, family: fontSans } },
          grid: { display: false },
          border: { color: '#cbc4b5' }
        },
        y: {
          min: 0.2,
          max: 1.0,
          ticks: { color: tickColor, font: { size: 9.5, family: fontSans } },
          grid: { color: gridColor },
          border: { color: '#cbc4b5' }
        }
      }
    }
  });

  // Menyorot tahun default (2015) pada grafik batang saat pertama kali dimuat
  setYear(2015);
}

// Menyorot tahun terpilih pada tombol navigasi cepat dan grafik luas terbakar
function setYear(yr) {
  document.getElementById('currentYearBadge').innerText = yr;
  document.querySelectorAll('.year-btn').forEach(btn => {
    btn.classList.toggle('active', btn.innerText.includes(yr.toString()));
  });

  if (burnedChart && timelineData.length > 0) {
    const idx = yr - 2001;
    if (idx >= 0 && idx < timelineData.length) {
      // Gunakan tinta gelap (#1f1d1a) untuk tahun aktif agar kontras di latar terang
      const colorsLandsat = timelineData.map((d, i) => i === idx ? '#1f1d1a' : '#8c3b2a');
      burnedChart.data.datasets[0].backgroundColor = colorsLandsat;
      burnedChart.update();
    }
  }
}
