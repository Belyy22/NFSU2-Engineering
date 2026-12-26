(() => {
  if (window.__nfsu2EngineeringBridgeInstalled) {
    // Upgrade path: an older bridge is already capturing car samples in this tab.
    // Add only the route feed to avoid duplicate telemetry capture.
    if (!window.__nfsu2EngineeringRouteBridgeV050) {
      window.__nfsu2EngineeringRouteBridgeV050 = true;
      const origin = location.origin;
      window.addEventListener('message', event => {
        if (event.source !== window || event.origin !== origin || event.data?.nfsu2 !== 'route') return;
        try { chrome.runtime.sendMessage({ type: 'NFSU2_ROUTE', payload: event.data }); } catch {}
      });
      window.postMessage({ nfsu2: 'standings-on' }, origin);
    }
    return;
  }
  window.__nfsu2EngineeringBridgeInstalled = true;

  let ready = false;
  let carInfo = null;
  let routeInfo = null;
  let retryTimer = null;
  let flushTimer = null;
  let lastSampleGameTime = -Infinity;
  let pending = [];
  let sending = false;
  // Keep requests comfortably below the local receiver's 2 MB body limit.
  // If a 413 still occurs, reduce the batch adaptively and retry the same samples.
  let batchSize = 20;
  let lastInfoFingerprint = '';
  let pageOrigin = location.origin;

  const postSubscribe = () => {
    window.postMessage({ nfsu2: 'car-on' }, pageOrigin);
    window.postMessage({ nfsu2: 'standings-on' }, pageOrigin);
  };
  const fingerprint = value => {
    try { return JSON.stringify(value?.dyno || {}) + '|' + (value?.carKey ?? '') + '|' + (value?.carModel ?? ''); }
    catch { return String(Date.now()); }
  };

  function compactCar(c) {
    return {
      nfsu2: 'car', v: c.v, frame: c.frame, time: c.time, dt: c.dt,
      car: c.car, state: c.state, units: c.units,
      carModel: c.carModel, carKey: c.carKey,
      speed: c.speed, speedFwd: c.speedFwd, rpm: c.rpm, gear: c.gear,
      throttle: c.throttle, brake: c.brake, handbrake: c.handbrake, clutch: c.clutch,
      steer: c.steer, steerAngle: c.steerAngle, slipAngle: c.slipAngle,
      accel: c.accel, angVel: c.angVel, yaw: c.yaw, pitch: c.pitch, roll: c.roll, airborne: c.airborne,
      rain: c.rain, wet: c.wet, cover: c.cover,
      drift: c.drift, race: c.race, map: c.map, track: c.track,
      district: c.district, area: c.area, camera: c.camera,
      input: c.input, events: c.events, wheels: c.wheels
    };
  }

  function queueSample(c) {
    if (!c || !c.car || !c.state?.world || c.state?.menu) return;
    const gameTime = Number(c.time);
    if (Number.isFinite(gameTime)) {
      if (gameTime - lastSampleGameTime < 0.095) return;
      lastSampleGameTime = gameTime;
    }
    const sample = compactCar(c);
    // Preserve only likely world-position fields for spatial diagnostics.
    // The exact coordinate schema is intentionally not assumed.
    const spatial = {};
    const feedProbe = [];
    const feedKeys = [];
    const spatialName = /(position|(^|[._])(pos|x|y|z)([._]|$)|location|coords?|coordinates|worldpos|worldposition|carpos|carposition|transform|matrix|translation|orientation|rotation|heading|origin|vector|forward|right|up)/i;
    const seen = new Set();
    function inspect(value, path, depth) {
      if (path && !seen.has(path)) { seen.add(path); feedKeys.push(path); }
      if (value == null || depth > 4 || feedProbe.length >= 180) return;
      if (typeof value === 'number' && Number.isFinite(value)) {
        feedProbe.push({ path, type: 'number', value });
        return;
      }
      if (Array.isArray(value)) {
        if (value.length >= 2 && value.length <= 16 && value.every(v => typeof v === 'number' && Number.isFinite(v))) {
          feedProbe.push({ path, type: `number[${value.length}]`, value: value.slice(0, 16) });
        } else if (value.length && value.length <= 12) {
          value.forEach((v, i) => { if (v && typeof v === 'object') inspect(v, `${path}[${i}]`, depth + 1); });
        }
        return;
      }
      if (typeof value === 'object') {
        for (const [key, child] of Object.entries(value)) {
          const childPath = path ? `${path}.${key}` : key;
          if (spatialName.test(childPath) && child && typeof child === 'object') {
            try {
              const packed = JSON.stringify(child);
              if (packed.length <= 2048) spatial[childPath] = child;
            } catch {}
          }
          inspect(child, childPath, depth + 1);
        }
      }
    }
    for (const [key, value] of Object.entries(c)) inspect(value, key, 0);
    sample._spatial = spatial;
    sample._spatialKeys = feedKeys;
    sample._feedProbe = feedProbe;
    sample._receivedAt = Date.now() / 1000;
    sample._carInfo = carInfo ? { carKey: carInfo.carKey, carModel: carInfo.carModel, name: carInfo.name, drivetrain: carInfo.drivetrain, mass: carInfo.mass, power: carInfo.power, dyno: carInfo.dyno } : null;
    pending.push(sample);
    // Bound memory if the local service is unavailable for a long period.
    if (pending.length > 18000) pending.splice(0, pending.length - 18000);
  }

  async function flush() {
    if (sending || pending.length === 0) return;
    sending = true;
    const samples = pending.splice(0, batchSize);
    try {
      const response = await chrome.runtime.sendMessage({
        type: 'NFSU2_BATCH',
        payload: { carInfo, routeInfo, samples, sentAt: Date.now() }
      });
      if (response?.status === 413 && samples.length > 1) {
        batchSize = Math.max(1, Math.floor(samples.length / 2));
        pending = samples.concat(pending);
      } else if (!response?.ok) {
        pending = samples.concat(pending);
      }
    } catch (error) {
      pending = samples.concat(pending);
    } finally {
      sending = false;
    }
  }

  window.addEventListener('message', event => {
    if (event.source !== window || event.origin !== pageOrigin || !event.data) return;
    const message = event.data;
    if (message.nfsu2 === 'feed-ready') {
      ready = true;
      if (retryTimer) clearInterval(retryTimer);
      retryTimer = null;
      return;
    }
    if (message.nfsu2 === 'route') {
      routeInfo = message;
      return;
    }
    if (message.nfsu2 === 'car-info') {
      carInfo = message;
      const fp = fingerprint(message);
      if (fp !== lastInfoFingerprint) {
        lastInfoFingerprint = fp;
        // Flush queued samples immediately with the newly observed setup.
        flush();
      }
      return;
    }
    if (message.nfsu2 === 'car') queueSample(message);
  }, false);

  postSubscribe();
  retryTimer = setInterval(() => { if (!ready) postSubscribe(); }, 1500);
  flushTimer = setInterval(flush, 1000);
  window.addEventListener('pagehide', () => {
    if (retryTimer) clearInterval(retryTimer);
    if (flushTimer) clearInterval(flushTimer);
    flush();
  }, { once: true });
})();
