(() => {
  const KEY = '__nfsu2EngineeringBridgeController';
  const existing = window[KEY];
  if (existing && existing.version === 5) {
    existing.reconnect();
    return;
  }
  if (existing?.stop) existing.stop();

  const pageOrigin = location.origin;
  let feedReady = false;
  let carInfo = null;
  let routeInfo = null;
  let retryTimer = null;
  let flushTimer = null;
  let healthTimer = null;
  let lastAcceptedWallAt = 0;
  let lastCarAt = 0;
  let rawCarCount = 0;
  let acceptedCount = 0;
  let sentCount = 0;
  let pending = [];
  let sending = false;
  let batchSize = 20;
  let lastInfoFingerprint = '';
  let infoPending = false;
  let lastHttpStatus = null;
  let lastBatchAt = 0;
  let lastBatchReceived = 0;
  let lastBatchStored = null;
  let lastError = null;
  let spatialSnapshots = [];
  let spatialReceivedCount = 0;
  let spatialAttachedCount = 0;
  let lastSpatialAt = 0;
  let lastSpatialAgeMs = null;
  let spatialState = 'waiting-for-u2ml';
  let stopped = false;

  const postSubscribe = () => {
    window.postMessage({ nfsu2: 'car-on' }, pageOrigin);
    window.postMessage({ nfsu2: 'standings-on' }, pageOrigin);
  };
  const fingerprint = value => {
    try { return JSON.stringify(value?.dyno || {}) + '|' + (value?.carKey ?? '') + '|' + (value?.carModel ?? ''); }
    catch { return String(Date.now()); }
  };
  function reportStatus() {
    if (stopped) return;
    const now = Date.now();
    const stage = acceptedCount > 0
      ? (lastHttpStatus >= 200 && lastHttpStatus < 300 ? 'capturing' : 'vehicle-detected')
      : (feedReady ? 'feed-ready' : 'injected');
    try {
      const statusMessage = chrome.runtime.sendMessage({
        type: 'NFSU2_BRIDGE_STATUS',
        payload: {
          version: 2, stage, feedReady, rawCarCount, acceptedCount,
          sentCount, pending: pending.length, batchSize,
          lastCarAt, lastBatchAt, lastBatchReceived, lastBatchStored, lastHttpStatus, lastError,
          spatialReceivedCount, spatialAttachedCount, lastSpatialAt, lastSpatialAgeMs, spatialState,
          updatedAt: now, url: location.href
        }
      });
      if (statusMessage?.catch) statusMessage.catch(() => {});
    } catch {}
  }
  function compactCar(c) {
    return {
      nfsu2: 'car', v: c.v, frame: c.frame, time: c.time, dt: c.dt,
      car: c.car, state: c.state, units: c.units,
      carModel: c.carModel, carKey: c.carKey,
      upgrades: c.upgrades, gears: c.gears, gearRatios: c.gearRatios,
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
  function isVec3(value) {
    return Array.isArray(value) && value.length === 3 && value.every(v => Number.isFinite(Number(v)));
  }
  function acceptSpatial(message) {
    spatialReceivedCount++;
    const now = Date.now();
    const timestampMs = Number(message.timestampMs);
    lastSpatialAt = Number.isFinite(timestampMs) ? timestampMs : now;
    const valid = message.valid === true && isVec3(message.position_m) && isVec3(message.velocity_mps);
    if (!valid) {
      spatialSnapshots = [];
      spatialState = message.reason || 'unavailable';
      return;
    }
    const rows = Array.isArray(message.orientation_rows) && message.orientation_rows.length === 3
      && message.orientation_rows.every(isVec3)
      ? message.orientation_rows.map(row => row.map(Number)) : null;
    spatialSnapshots.push({
      timestamp_ms: timestampMs,
      position_m: message.position_m.map(Number),
      velocity_mps: message.velocity_mps.map(Number),
      orientation_rows: rows,
      forward: isVec3(message.forward) ? message.forward.map(Number) : null,
      game_frame: Number.isInteger(message.gameFrame) ? message.gameFrame : null,
      in_world: message.inWorld === true,
      driving: message.driving === true,
      flow: Number.isFinite(Number(message.flow)) ? Number(message.flow) : null,
      race_state: Number.isFinite(Number(message.raceState)) ? Number(message.raceState) : null,
      mover_type: Number.isFinite(Number(message.moverType)) ? Number(message.moverType) : null,
      frame_source: message.frameSource === 'game' ? 'game' : 'screen',
      coordinate_system: 'world-metres-z-up'
    });
    if (spatialSnapshots.length > 48) spatialSnapshots.shift();
    spatialState = 'available';
  }
  function spatialForSample(sampleTimeMs) {
    if (!spatialSnapshots.length) return null;
    let nearest = null;
    let bestAge = Infinity;
    for (const candidate of spatialSnapshots) {
      const age = sampleTimeMs - candidate.timestamp_ms;
      if (Math.abs(age) < Math.abs(bestAge)) { bestAge = age; nearest = candidate; }
    }
    if (!nearest || Math.abs(bestAge) > 250) return null;
    lastSpatialAgeMs = Math.round(bestAge);
    return { ...nearest, age_ms: Math.round(bestAge), matched_at_ms: sampleTimeMs };
  }
  function queueSample(c) {
    rawCarCount++;
    lastCarAt = Date.now();
    if (!c || !c.car || !c.state?.world || c.state?.menu) return;
    // Throttle with the local wall clock, not game time. Revived's game
    // clock can pause or reset when changing vehicles/areas; using it here
    // could permanently stop capture after a reset and miss stationary data.
    const wallNow = Date.now();
    if (wallNow - lastAcceptedWallAt < 95) return;
    lastAcceptedWallAt = wallNow;
    const sample = compactCar(c);
    const spatial = {};
    const feedProbe = [];
    const matchedSpatial = spatialForSample(wallNow);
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
    if (matchedSpatial) {
      spatial.u2ml = matchedSpatial;
      feedKeys.push('u2ml.position_m', 'u2ml.velocity_mps', 'u2ml.orientation_rows', 'u2ml.forward');
      spatialAttachedCount++;
    }
    sample._spatial = spatial;
    sample._spatialKeys = feedKeys;
    sample._feedProbe = feedProbe;
    sample._receivedAt = Date.now() / 1000;
    sample._carInfo = carInfo ? { carKey: carInfo.carKey, carModel: carInfo.carModel, name: carInfo.name, drivetrain: carInfo.drivetrain, mass: carInfo.mass, power: carInfo.power,
      upgrades: carInfo.upgrades, gears: carInfo.gears, gearRatios: carInfo.gearRatios, dyno: carInfo.dyno } : null;
    pending.push(sample);
    acceptedCount++;
    if (pending.length > 18000) pending.splice(0, pending.length - 18000);
  }
  async function flush() {
    if (stopped || sending || (pending.length === 0 && !infoPending)) return;
    sending = true;
    const samples = pending.splice(0, batchSize);
    const infoFingerprintAtSend = fingerprint(carInfo);
    try {
      const response = await chrome.runtime.sendMessage({
        type: 'NFSU2_BATCH',
        payload: { carInfo, routeInfo, samples, sentAt: Date.now() }
      });
      lastBatchAt = Date.now();
      lastHttpStatus = Number.isInteger(response?.status) ? response.status : null;
      lastError = response?.error || (response?.data?.error ?? null);
      lastBatchReceived = Number.isFinite(response?.data?.received) ? response.data.received : samples.length;
      lastBatchStored = Number.isFinite(response?.data?.stored) ? response.data.stored : null;
      if (response?.status === 413 && samples.length > 1) {
        batchSize = Math.max(1, Math.floor(samples.length / 2));
        pending = samples.concat(pending);
      } else if (response?.ok) {
        sentCount += samples.length;
        if (infoPending && fingerprint(carInfo) === infoFingerprintAtSend) infoPending = false;
      } else {
        pending = samples.concat(pending);
      }
    } catch (error) {
      lastError = String(error);
      lastHttpStatus = null;
      pending = samples.concat(pending);
    } finally {
      sending = false;
      reportStatus();
    }
  }
  function onMessage(event) {
    if (event.source !== window || event.origin !== pageOrigin || !event.data) return;
    const message = event.data;
    if (message.nfsu2 === 'engineering-spatial') {
      acceptSpatial(message);
      reportStatus();
      return;
    }
    if (message.nfsu2 === 'feed-ready') {
      feedReady = true;
      reportStatus();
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
        infoPending = true;
        flush();
      }
      reportStatus();
      return;
    }
    if (message.nfsu2 === 'car') queueSample(message);
  }
  function reconnect() {
    if (stopped) return;
    postSubscribe();
    reportStatus();
  }
  function stop() {
    stopped = true;
    window.removeEventListener('message', onMessage, false);
    if (retryTimer) clearInterval(retryTimer);
    if (flushTimer) clearInterval(flushTimer);
    if (healthTimer) clearInterval(healthTimer);
    window.removeEventListener('pagehide', onPageHide);
  }
  function onPageHide() {
    flush();
    stop();
  }

  const controller = { version: 5, reconnect, stop };
  window[KEY] = controller;
  window.__nfsu2EngineeringBridgeInstalled = true;
  window.addEventListener('message', onMessage, false);
  window.addEventListener('pagehide', onPageHide, { once: true });
  reconnect();
  // Do not treat feed-ready as proof that telemetry is still flowing.
  // Re-subscribe whenever car messages go stale, even after a prior ready event.
  retryTimer = setInterval(() => {
    if (!lastCarAt || Date.now() - lastCarAt > 2500) reconnect();
  }, 2000);
  flushTimer = setInterval(flush, 1000);
  healthTimer = setInterval(reportStatus, 2000);
  reportStatus();
})();
