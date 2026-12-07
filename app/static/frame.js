const $ = id => document.getElementById(id);

let photos = [];
let index = 0;
let paused = false;
let active = 0;
let cfg = {};
let slideTimer = null;
let recoveryTimer = null;
let recoveryDelay = 15000;
let photoListRequestInFlight = false;
let transitionBusy = false;
let queuedRender = false;
let renderSerial = 0;
let streamProblem = false;
let sleep = false;
let manualWake = false;

const images = [$('photoA'), $('photoB')];

const weatherIcons = {
  sun: '☀', partly: '⛅', cloud: '☁', fog: '〰', rain: '🌧', snow: '❄', storm: '⛈'
};
const weatherNames = {
  0:'Clear', 1:'Mainly clear', 2:'Partly cloudy', 3:'Overcast', 45:'Fog', 48:'Rime fog',
  51:'Light drizzle', 53:'Drizzle', 55:'Heavy drizzle', 61:'Light rain', 63:'Rain', 65:'Heavy rain',
  71:'Light snow', 73:'Snow', 75:'Heavy snow', 80:'Rain showers', 81:'Rain showers', 82:'Heavy showers',
  95:'Thunderstorm', 96:'Thunderstorm', 99:'Thunderstorm'
};

function weatherType(code) {
  const n = Number(code);
  if ([0, 1].includes(n)) return 'sun';
  if (n === 2) return 'partly';
  if (n === 3) return 'cloud';
  if ([45, 48].includes(n)) return 'fog';
  if ([51, 53, 55, 61, 63, 65, 80, 81, 82].includes(n)) return 'rain';
  if ([71, 73, 75].includes(n)) return 'snow';
  if ([95, 96, 99].includes(n)) return 'storm';
  return 'cloud';
}

function hasVisiblePhoto() {
  return images.some(img => img.classList.contains('visible') && img.dataset.photoId && img.naturalWidth > 0);
}

function showEmpty(message) {
  // Keep the last successful photograph on screen during transient network errors.
  if (hasVisiblePhoto() && streamProblem) {
    hideEmpty();
    return;
  }
  $('emptyMessage').textContent = message;
  $('empty').hidden = false;
}
function hideEmpty() { $('empty').hidden = true; }

function showControls() {
  $('stage').classList.add('show-controls');
  clearTimeout(window.piframeControlsTimer);
  window.piframeControlsTimer = setTimeout(() => $('stage').classList.remove('show-controls'), 3500);
}

function fadeMilliseconds() {
  const value = Number(cfg.transition_ms);
  return Math.max(250, Math.min(1800, Number.isFinite(value) ? value : 1100));
}

function setAmbient(photo, photoId) {
  const ambient = $('ambient');
  const isPortrait = photo.naturalHeight > photo.naturalWidth * 1.08;
  if (!isPortrait) {
    ambient.classList.remove('active');
    ambient.style.backgroundImage = 'none';
    ambient.dataset.photoId = '';
    return;
  }
  if (ambient.dataset.photoId !== String(photoId)) {
    ambient.dataset.photoId = String(photoId);
    // The server returns a small 384x600 stream for the blurred fill.
    ambient.style.backgroundImage = `url("/api/google/photo/${encodeURIComponent(photoId)}?ambient=1")`;
  }
  ambient.classList.add('active');
}

// Two image elements provide a true crossfade. Only the incoming image is
// fetched; after the transition the outgoing src is removed to release memory.
function renderPhoto() {
  if (!photos.length) return;
  if (transitionBusy) { queuedRender = true; return; }

  const photo = photos[index];
  if (!photo || !photo.id) return;
  if (images[active].dataset.photoId === String(photo.id) && hasVisiblePhoto()) return;

  const requestId = ++renderSerial;
  const next = (active + 1) % 2;
  const incoming = images[next];
  const outgoingIndex = active;

  incoming.onload = null;
  incoming.onerror = null;
  incoming.classList.remove('visible');
  incoming.removeAttribute('src');
  incoming.dataset.photoId = String(photo.id);

  incoming.onload = () => {
    if (requestId !== renderSerial) return;
    streamProblem = false;
    recoveryDelay = 15000;
    clearTimeout(recoveryTimer);
    recoveryTimer = null;

    requestAnimationFrame(() => {
      if (requestId !== renderSerial) return;
      setAmbient(incoming, photo.id);
      incoming.classList.add('visible');
      images[outgoingIndex].classList.remove('visible');
      active = next;
      transitionBusy = true;
      hideEmpty();

      window.setTimeout(() => {
        if (requestId !== renderSerial) return;
        const outgoing = images[outgoingIndex];
        outgoing.onload = null;
        outgoing.onerror = null;
        outgoing.removeAttribute('src');
        outgoing.dataset.photoId = '';
        transitionBusy = false;
        if (queuedRender) {
          queuedRender = false;
          renderPhoto();
        } else {
          resetSlideTimer();
        }
      }, fadeMilliseconds() + 120);
    });
  };

  incoming.onerror = () => {
    if (requestId !== renderSerial) return;
    incoming.onload = null;
    incoming.onerror = null;
    incoming.removeAttribute('src');
    incoming.dataset.photoId = '';
    streamProblem = true;
    clearTimeout(slideTimer);

    if (!hasVisiblePhoto()) {
      showEmpty(navigator.onLine
        ? 'Connecting to Google Photos. PiFrame will retry automatically.'
        : 'Waiting for Wi-Fi. Your photos will return when the connection is restored.');
    }
    scheduleNetworkRecovery();

    if (transitionBusy) {
      transitionBusy = false;
      if (queuedRender) { queuedRender = false; renderPhoto(); }
    }
  };

  incoming.src = `/api/google/photo/${encodeURIComponent(photo.id)}`;
}

function advance(step = 1) {
  if (!photos.length || photos.length < 2) return;
  index = (index + step + photos.length) % photos.length;
  renderPhoto();
}

function resetSlideTimer() {
  clearTimeout(slideTimer);
  if (!paused && !sleep && photos.length > 1) {
    const seconds = Math.max(8, Math.min(600, Number(cfg.slide_seconds) || 15));
    slideTimer = setTimeout(() => advance(1), seconds * 1000);
  }
}

async function loadPhotos() {
  if (photoListRequestInFlight) return;
  photoListRequestInFlight = true;
  try {
    const response = await fetch('/api/photos', { cache: 'no-store' });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Google Photos is not ready.');

    const freshPhotos = Array.isArray(data.photos) ? data.photos : [];
    const oldIds = photos.map(p => p.id).join('|');
    const newIds = freshPhotos.map(p => p.id).join('|');
    photos = freshPhotos;

    if (!photos.length) {
      clearTimeout(slideTimer);
      if (!hasVisiblePhoto()) showEmpty('No Google Photos selected yet. Open Settings and choose photos to stream online.');
      return;
    }

    if (oldIds !== newIds) index = 0;
    if (oldIds !== newIds || !hasVisiblePhoto() || streamProblem) {
      renderPhoto();
    }
  } catch (error) {
    streamProblem = true;
    clearTimeout(slideTimer);
    const message = error.message || 'Google Photos is temporarily unavailable.';
    if (!hasVisiblePhoto()) showEmpty(message.includes('expired')
      ? 'Your Google Photos selection has expired. Open Settings and select photos again.'
      : 'Waiting for Google Photos. PiFrame will retry automatically.');
    scheduleNetworkRecovery();
  } finally {
    photoListRequestInFlight = false;
  }
}

function scheduleNetworkRecovery(delay = recoveryDelay) {
  if (recoveryTimer) return;
  recoveryTimer = setTimeout(async () => {
    recoveryTimer = null;
    if (!navigator.onLine) {
      recoveryDelay = Math.min(90000, Math.max(15000, recoveryDelay * 1.6));
      scheduleNetworkRecovery(recoveryDelay);
      return;
    }
    await loadPhotos();
    await loadWeather();
    if (streamProblem) {
      recoveryDelay = Math.min(90000, Math.max(15000, recoveryDelay * 1.6));
      scheduleNetworkRecovery(recoveryDelay);
    }
  }, Math.max(1000, delay));
}

function tickClock() {
  const now = new Date();
  const use12Hour = cfg.clock_format === '12h';
  $('clock').textContent = now.toLocaleTimeString('en-IN', {
    hour: '2-digit', minute: '2-digit', hour12: use12Hour
  });
  $('clock').setAttribute('aria-label', now.toLocaleTimeString('en-IN', {
    hour: 'numeric', minute: '2-digit', hour12: use12Hour
  }));
  $('weekday').textContent = now.toLocaleDateString('en-IN', { weekday: 'long' });
  $('date').textContent = now.toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' });
  checkSleep();
}

function minutesOf(value) {
  const [hours, minutes] = String(value || '00:00').split(':').map(Number);
  return hours * 60 + minutes;
}
function inSleepWindow(now, start, end) {
  if (start === end) return false;
  return start < end ? now >= start && now < end : now >= start || now < end;
}
function checkSleep() {
  if (!cfg.sleep_enabled) return;
  const now = new Date();
  const current = now.getHours() * 60 + now.getMinutes();
  const start = minutesOf(cfg.sleep_time);
  const end = minutesOf(cfg.wake_time);
  const shouldSleep = inSleepWindow(current, start, end);
  if (current === end) manualWake = false;
  if (shouldSleep && manualWake) return;
  if (shouldSleep !== sleep) {
    sleep = shouldSleep;
    $('sleepScreen').classList.toggle('active', sleep);
    if (sleep) clearTimeout(slideTimer);
    else resetSlideTimer();
  }
}

async function loadWeather() {
  try {
    const response = await fetch('/api/weather', { cache: 'no-store' });
    const weather = await response.json();
    if (!response.ok || !weather.available || !Number.isFinite(Number(weather.temperature))) return;

    const locationText = String(weather.location || '').trim();
    const location = /^(set your location|unknown location|configured location)$/i.test(locationText) ? '' : locationText;
    const code = Number(weather.code);
    const type = weatherType(code);
    $('weatherIcon').textContent = weatherIcons[type];
    $('weatherIcon').className = `weather-icon weather-${type}`;
    $('weatherMain').textContent = `${Math.round(weather.temperature)}°`;
    $('weatherDetail').textContent = [weatherNames[code] || 'Current weather', location].filter(Boolean).join(' · ');
    $('weather').hidden = false;
  } catch (error) {
    // Keep the last valid weather reading visible during a temporary outage.
  }
}

$('prev').addEventListener('click', () => { advance(-1); showControls(); });
$('next').addEventListener('click', () => { advance(1); showControls(); });
$('play').addEventListener('click', () => {
  paused = !paused;
  $('play').textContent = paused ? '▶' : 'Ⅱ';
  resetSlideTimer();
  showControls();
});
$('stage').addEventListener('pointerdown', () => {
  if (sleep) {
    manualWake = true;
    sleep = false;
    $('sleepScreen').classList.remove('active');
    resetSlideTimer();
  }
  showControls();
});
$('sleepScreen').addEventListener('pointerdown', () => {
  manualWake = true;
  sleep = false;
  $('sleepScreen').classList.remove('active');
  resetSlideTimer();
});

window.addEventListener('offline', () => {
  streamProblem = true;
  clearTimeout(slideTimer);
  if (!hasVisiblePhoto()) showEmpty('Waiting for Wi-Fi. PiFrame will resume automatically when the connection returns.');
  scheduleNetworkRecovery(15000);
});
window.addEventListener('online', () => {
  streamProblem = true;
  recoveryDelay = 15000;
  clearTimeout(recoveryTimer);
  recoveryTimer = null;
  scheduleNetworkRecovery(1000);
  loadWeather();
});

async function init() {
  try {
    const response = await fetch('/api/config', { cache: 'no-store' });
    cfg = await response.json();
  } catch (error) {
    cfg = { clock_format: '24h', slide_seconds: 15, transition_ms: 1100 };
  }

  document.documentElement.style.setProperty('--fade-duration', `${fadeMilliseconds()}ms`);
  await loadPhotos();
  tickClock();
  setInterval(tickClock, 1000);
  loadWeather();
  setInterval(loadWeather, 15 * 60 * 1000);
  // Refresh selection metadata and temporary Picker URLs, never image files.
  setInterval(loadPhotos, 5 * 60 * 1000);
  // Catch captive-portal / router recovery where Chromium's online event is late.
  setInterval(() => {
    if (navigator.onLine && streamProblem) scheduleNetworkRecovery(1000);
  }, 60000);
}

init();
