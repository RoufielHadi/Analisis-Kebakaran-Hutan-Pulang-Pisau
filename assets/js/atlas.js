'use strict';

const ui = Object.fromEntries(['year', 'prev', 'next', 'status', 'metrics', 'reference',
  'reference-control', 'show-reference', 'summary'].map(id => [id, document.getElementById(id)]));
const integer = new Intl.NumberFormat('id-ID');
const decimal = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 4 });
const labels = {
  0: 'Keduanya negatif', 1: 'Hanya Landsat positif', 2: 'Hanya MODIS positif',
  3: 'Keduanya positif', 255: 'Tanpa pengamatan bersama'
};

async function readJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path);
  return response.json();
}

function addMetrics(row) {
  const items = [['Sel valid bersama', row.valid, integer], ['Landsat positif (ha)', row.L_ha, decimal],
    ['MODIS positif (ha)', row.M_ha, decimal], ['IoU tahunan', row.iou, decimal],
    ['Dice tahunan', row.dice, decimal]];
  ui.metrics.replaceChildren(...items.map(([label, value, formatter]) => {
    const line = document.createElement('div');
    const name = document.createElement('dt');
    const number = document.createElement('dd');
    name.textContent = label;
    number.textContent = value === null ? '—' : formatter.format(value);
    line.append(name, number);
    return line;
  }));
}

async function init() {
  const [data, boundary] = await Promise.all([readJson('data/dashboard.json'), readJson('data/pulang_pisau.geojson')]);
  const map = L.map('map', { scrollWheelZoom: false }).fitBounds(data.bounds);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', maxZoom: 18
  }).addTo(map);
  L.control.scale({ imperial: false }).addTo(map);
  L.geoJSON(boundary, { style: { color: '#284d40', weight: 1.6, fill: false } }).addTo(map);
  const points = L.layerGroup(data.reference.points.map(point => {
    const marker = L.circleMarker([point.lat, point.lon], {
      radius: 6, color: '#fff', weight: 2, fillOpacity: 1,
      fillColor: point.label === 'YES' ? '#832e37' : '#185a63'
    });
    const popup = document.createElement('p');
    popup.textContent = 'Titik ' + point.id + ' · Sentinel-2: ' +
      (point.label === 'YES' ? 'terbakar' : 'tidak terbakar') + ' · ' + labels[point.category];
    return marker.bindPopup(popup);
  }));
  let overlay;
  const opacity = document.getElementById('opacity');
  opacity.addEventListener('input', () => overlay.setOpacity(opacity.value / 100));
  function selectYear(year) {
    ui.year.value = year;
    render();
  }
  document.getElementById('open-sites').addEventListener('click', () => {
    ui['show-reference'].checked = true;
    selectYear(data.reference.year);
    map.fitBounds(data.bounds);
    document.querySelector('.study').scrollIntoView({block: 'start'});
  });
  const bars = data.timeline.map(row => {
    const button = document.createElement('button');
    const score = row.iou === null ? 'tidak tersedia' : decimal.format(row.iou);
    button.title = row.year + ' · IoU ' + score;
    button.setAttribute('aria-label', button.title);
    const bar = document.createElement('span');
    bar.style.height = Math.max(2, row.iou * 300) + 'px';
    if (row.iou === null) {
      bar.className = 'gap';
      bar.textContent = '×';
    }
    button.append(bar, String(row.year).slice(-2));
    button.addEventListener('click', () => selectYear(row.year));
    document.getElementById('years').append(button);
    return button;
  });
  function render() {
    const index = ui.year.selectedIndex;
    const row = data.timeline[index];
    const showPoints = row.year === data.reference.year;
    if (overlay) map.removeLayer(overlay);
    const image = L.imageOverlay('assets/annual/' + row.year + '.png', data.bounds, {
      alt: 'Peta deteksi kebakaran ' + row.year, opacity: opacity.value / 100
    }).on('error', () => {
      if (overlay === image) ui.status.textContent = 'Peta tahun ini gagal dimuat.';
    }).addTo(map);
    overlay = image;
    ui.prev.disabled = index === 0;
    ui.next.disabled = index === data.timeline.length - 1;
    ui.status.textContent = row.valid === 0
      ? 'September 2023 MODIS hilang. Peta menampilkan deteksi Landsat yang tersedia dan metrik bersama dikosongkan.'
      : 'Luas positif dihitung pada sel yang teramati oleh kedua sensor.';
    document.getElementById('map-year').textContent = 'Juli – November ' + row.year;
    document.getElementById('selected-score').textContent = row.year + '   /   ' +
      (row.iou === null ? 'Tanpa data bersama' : decimal.format(row.iou));
    bars.forEach((button, i) => button.setAttribute('aria-pressed', i === index));
    addMetrics(row);
    ui['reference-control'].hidden = !showPoints;
    map.removeLayer(points);
    if (showPoints && ui['show-reference'].checked) points.addTo(map);
    ui.reference.textContent = showPoints
      ? '30 titik interpretasi tahunan. Merah menandai label terbakar, biru menandai label tidak terbakar. Klik titik untuk melihat hasil sensor.'
      : 'Label referensi lokal belum tersedia untuk tahun ini. Pilih 2019 untuk melihat titik.';
  }
  ui.year.replaceChildren(...data.timeline.map(row => new Option(row.year, row.year)));
  ui.year.value = data.reference.year;
  ui.year.addEventListener('change', render);
  ui.prev.addEventListener('click', () => { ui.year.selectedIndex--; render(); });
  ui.next.addEventListener('click', () => { ui.year.selectedIndex++; render(); });
  ui['show-reference'].addEventListener('change', render);
  for (const row of data.summary) {
    const tr = ui.summary.insertRow();
    for (const value of [row.grid === '250' ? '250 m' : 'MODIS asli', 'F ≥ ' + row.F,
      integer.format(row.valid), decimal.format(row.iou), decimal.format(row.dice)]) {
      tr.insertCell().textContent = value;
    }
  }
  render();
}
init().catch(error => {
  ui.status.textContent = 'Data atau komponen peta gagal dimuat.';
  console.error(error);
});
