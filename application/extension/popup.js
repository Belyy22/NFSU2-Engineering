const status = document.getElementById('status');
const pairButton = document.getElementById('pair');
const pairingCode = document.getElementById('pairingCode');
const reconnectButton = document.getElementById('reconnect');

pairButton.addEventListener('click', async () => {
  const code = pairingCode.value.trim();
  if (!code) {
    status.textContent = 'Pegá el código temporal que muestra el dashboard local.';
    return;
  }
  pairButton.disabled = true;
  status.textContent = 'Emparejando…';
  try {
    const response = await fetch('http://127.0.0.1:8765/api/pair', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code }),
      cache: 'no-store'
    });
    const data = await response.json();
    if (!response.ok || !data.token) throw new Error(data.error || `HTTP ${response.status}`);
    await chrome.storage.local.set({ bridgeToken: data.token });
    pairingCode.value = '';
    status.textContent = 'Emparejamiento completado. El token quedó guardado en este perfil.';
    document.getElementById('version').textContent = 'Servicio local: emparejamiento confirmado';
  } catch (error) {
    status.textContent = String(error);
  } finally {
    pairButton.disabled = false;
  }
});

function describeBridge(item) {
  if (!item) return 'Sin diagnóstico de la pestaña. Pulsá «Conectar pestaña» y esperá unos segundos.';
  const age = item.updatedAt ? Math.max(0, Math.round((Date.now() - item.updatedAt) / 1000)) : null;
  const fresh = age !== null && age <= 6;
  if (!fresh) return 'El diagnóstico está desactualizado. Recargá la pestaña del juego y volvé a conectar.';
  const carAge = item.lastCarAt ? Math.max(0, Math.round((Date.now() - item.lastCarAt) / 1000)) : null;
  const batchAge = item.lastBatchAt ? Math.max(0, Math.round((Date.now() - item.lastBatchAt) / 1000)) : null;
  if (item.lastHttpStatus === 413) return `El servidor rechazó el lote (HTTP 413). Tamaño actual: ${item.batchSize}. Revisar límite del envío.`;
  if (item.lastHttpStatus === 401 || item.lastHttpStatus === 403) return `El servidor rechazó la autenticación (HTTP ${item.lastHttpStatus}). Revisá el emparejamiento.`;
  if (carAge !== null && carAge > 6) return `Sin mensajes nuevos del juego hace ${carAge}s. Último envío hace ${batchAge ?? '—'}s. Revisar feed.`;
  if (batchAge !== null && batchAge > 6) return `Feed activo, pero no se enviaron muestras nuevas hace ${batchAge}s. Recibidas del juego: ${item.rawCarCount}; aceptadas: ${item.acceptedCount}; enviadas: ${item.sentCount}; pendientes: ${item.pending}.`;
  if (item.sentCount > 0) {
    const stored = item.lastBatchStored === null || item.lastBatchStored === undefined
      ? 'sin confirmación de guardado'
      : `último lote guardado por servidor: ${item.lastBatchStored}/${item.lastBatchReceived}`;
    return `Capturando: ${item.sentCount} muestras enviadas. Pendientes: ${item.pending}. ${stored}.`;
  }
  if (item.acceptedCount > 0) return `Vehículo detectado; todavía no se confirmó el envío. Pendientes: ${item.pending}. ${item.lastError || ''}`;
  if (item.rawCarCount > 0) return `Feed activo (${item.rawCarCount} mensajes), pero ninguno pasó el filtro de mundo/vehículo.`;
  if (item.feedReady) return 'Feed listo; esperando datos del vehículo. El puente volverá a suscribirse automáticamente.';
  return 'Puente inyectado; esperando confirmación del feed de Revived.';
}
function refreshStatus() {
  chrome.runtime.sendMessage({ type: 'NFSU2_GET_BRIDGE_STATUS' }, response => {
    if (chrome.runtime.lastError || !response) return;
    const statuses = (response.statuses || []).sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
    const item = statuses[0];
    const spatial = item?.spatialAttachedCount > 0
      ? ` U2 Mod Loader: ${item.spatialAttachedCount} muestras con posición asociada.`
      : item?.spatialReceivedCount > 0
        ? ` U2 Mod Loader detectado, pero sin posición sincronizada reciente (${item.spatialState || 'sin datos'}).`
        : ' U2 Mod Loader: esperando el complemento de captura espacial.';
    status.textContent = describeBridge(item) + spatial;
  });
}
reconnectButton.addEventListener('click', () => {
  status.textContent = 'Buscando pestañas de NFSU2…';
  reconnectButton.disabled = true;
  reconnectButton.textContent = 'Buscando…';
  chrome.runtime.sendMessage({ type: 'NFSU2_RECONNECT_ACTIVE_TAB' }, response => {
    reconnectButton.disabled = false;
    reconnectButton.textContent = 'Conectar pestaña de NFSU2 abierta';
    if (chrome.runtime.lastError) {
      status.textContent = 'Error de comunicación: ' + chrome.runtime.lastError.message;
      return;
    }
    if (!response) {
      status.textContent = 'El servicio de extensión no respondió.';
      return;
    }
    if (!response.ok) {
      status.textContent = response.error || 'No se pudo conectar.';
      return;
    }
    status.textContent = 'Script inyectado. Comprobando feed y recepción de muestras…';
    setTimeout(refreshStatus, 500);
    setTimeout(refreshStatus, 1500);
    setTimeout(refreshStatus, 3000);
  });
});
refreshStatus();
const statusPoll = setInterval(refreshStatus, 1500);
window.addEventListener('unload', () => clearInterval(statusPoll), { once: true });
