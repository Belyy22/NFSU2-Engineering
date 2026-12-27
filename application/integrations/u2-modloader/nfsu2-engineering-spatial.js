// NFSU2 Engineering spatial telemetry source for U2 Mod Loader.
// Read-only: observes game state and posts snapshots; never writes game memory or controls.
(() => {
  if (window.__nfsu2EngineeringSpatialModLoaded) return;
  if (!globalThis.U2ML || typeof globalThis.U2ML.register !== 'function') {
    console.warn('[NFSU2 Engineering] U2 Mod Loader API not available; spatial source not registered.');
    return;
  }
  window.__nfsu2EngineeringSpatialModLoaded = true;
  let lastSentAt = 0;
  let lastValid = false;
  const finiteVec3 = value => Array.isArray(value) && value.length === 3
    && value.every(component => Number.isFinite(Number(component)));
  const safeRows = value => Array.isArray(value) && value.length === 3
    && value.every(finiteVec3) ? value.map(row => row.map(Number)) : null;

  U2ML.register({
    id: 'nfsu2_engineering_spatial',
    name: 'NFSU2 Engineering: spatial capture',
    defaultOn: true,
    runOn: 'game',
    frame(api, dt, store, info) {
      const now = Date.now();
      if (now - lastSentAt < 40) return;
      lastSentAt = now;
      const game = api.game;
      const inWorld = !!game.inWorld();
      const position = game.carPos();
      const velocity = game.carVel();
      const valid = inWorld && finiteVec3(position) && finiteVec3(velocity);
      if (!valid && !lastValid) return;
      lastValid = valid;
      const rows = valid ? safeRows(game.carRows()) : null;
      const forward = valid && finiteVec3(game.carForward()) ? game.carForward().map(Number) : null;
      window.postMessage({
        nfsu2: 'engineering-spatial',
        version: 1,
        timestampMs: now,
        valid,
        reason: valid ? null : 'car-or-world-unavailable',
        inWorld,
        driving: !!game.driving(),
        flow: game.flow(),
        raceState: game.raceState(),
        moverType: game.moverType(),
        gameFrame: Number.isInteger(info?.frame) ? info.frame : null,
        frameSource: info?.on === 'game' ? 'game' : 'screen',
        position_m: valid ? position.map(Number) : null,
        velocity_mps: valid ? velocity.map(Number) : null,
        orientation_rows: rows,
        forward,
      }, location.origin);
    },
    status() { return 'lectura espacial de solo lectura'; },
  });
})();
