const $ = id => document.getElementById(id);
let activeSession = false;

async function loadSettings() {
  const c = await (await fetch('/api/config', {cache:'no-store'})).json();
  for (const k of ['latitude','longitude','location_label','slide_seconds','transition_ms','sleep_time','wake_time','clock_format']) $(k).value = c[k] ?? '';
  $('weather_location_mode').value = c.weather_location_mode || 'ip';
  await detectLocation(false);
  $('sleep_enabled').checked = !!c.sleep_enabled;
}

async function loadPhotos() {
  try {
    const r = await fetch('/api/photos', {cache:'no-store'});
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'No active cloud selection.');
    $('selectedCount').textContent = `${d.photos.length} Google Photos image(s) selected for online streaming.`;
    $('selectedNote').textContent = 'Only photo IDs and selection metadata are kept on the Pi. Image files are not saved to local storage.';
  } catch (e) {
    $('selectedCount').textContent = 'No active Google Photos selection.';
    $('selectedNote').textContent = e.message;
  }
}

$('settingsForm').onsubmit = async e => {
  e.preventDefault();
  const data = {};
  for (const k of ['latitude','longitude']) data[k] = $(k).value === '' ? null : Number($(k).value);
  for (const k of ['location_label','sleep_time','wake_time']) data[k] = $(k).value;
  data.weather_location_mode = $('weather_location_mode').value;
  for (const k of ['slide_seconds','transition_ms']) data[k] = Number($(k).value);
  data.clock_format = $('clock_format').value;
  data.sleep_enabled = $('sleep_enabled').checked;
  const r = await fetch('/api/config', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
  $('saveStatus').textContent = r.ok ? 'Saved.' : 'Save failed.';
};

async function googleStatus() {
  try {
    const s = await (await fetch('/api/google/status', {cache:'no-store'})).json();
    $('googleStatus').textContent = s.connected
      ? `Google Photos connected. ${s.selected_photos || 0} selected image(s). Online streaming mode is enabled.`
      : s.configured ? 'Google Photos credentials are configured; connect your account.' : 'Add credentials.json first (see README).';
  } catch (e) { $('googleStatus').textContent = 'Unable to check Google Photos.'; }
}

$('pickGoogle').onclick = async () => {
  $('googleMessage').textContent = 'Creating Google Photos selection session…';
  try {
    const r = await fetch('/api/google/pick', {method:'POST'});
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    $('pickerQr').src = d.qr;
    $('pickerLink').href = d.picker_uri;
    $('pickerBox').hidden = false;
    $('googleMessage').textContent = 'Scan the QR code, choose photos, then return here.';
    activeSession = true;
  } catch (e) { $('googleMessage').textContent = e.message; }
};

$('finishImport').onclick = async () => {
  if (!activeSession) return;
  $('googleMessage').textContent = 'Checking your Google Photos selection. Images will not be downloaded to the Pi…';
  $('finishImport').disabled = true;
  try {
    const r = await fetch('/api/google/import', {method:'POST'});
    const d = await r.json();
    if (!r.ok) throw new Error(d.error);
    $('googleMessage').textContent = `${d.selected} photo(s) selected. Online streaming is ready; image files are not downloaded.`;
    activeSession = false;
    $('pickerBox').hidden = true;
    await loadPhotos();
    await googleStatus();
  } catch (e) { $('googleMessage').textContent = e.message; }
  finally { $('finishImport').disabled = false; }
};

loadSettings();
loadPhotos();
googleStatus();

async function detectLocation(force = true) {
  const status = $('locationStatus');
  if (!status) return;
  status.textContent = 'Detecting approximate location from public IP…';
  try {
    const r = force
      ? await fetch('/api/location/refresh', {method:'POST', cache:'no-store'})
      : await fetch('/api/location', {cache:'no-store'});
    const d = await r.json();
    if (!r.ok || !d.available) throw new Error(d.message || 'Location detection failed');
    status.textContent = `Detected: ${d.location} (approximate IP location)`;
  } catch (e) {
    status.textContent = `IP location unavailable: ${e.message}`;
  }
}

const detectButton = $('detectLocation');
if (detectButton) detectButton.onclick = () => detectLocation(true);
