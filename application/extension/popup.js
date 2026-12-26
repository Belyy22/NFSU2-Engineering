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
  if (item.lastHttpStatus === 413) return `El servidor rechazó el lote (HTTP 413). Tamaño actual: ${item.batchSize}. Revisar límite del envío.`;
  if (item.lastHttpStatus === 401 || item.lastHttpStatus === 403) return `El servidor rechazó la autenticación (HTTP ${item.lastHttpStatus}). Revisá el emparejamiento.`;
  if (item.sentCount > 0) return `Capturando: ${item.sentCount} muestras enviadas. Pendientes: ${item.pending}.`;
  if (item.acceptedCount > 0) return `Vehículo detectado; todavía no se confirmó el envío. Pendientes: ${item.pending}. ${item.lastError || ''}`;
  if (item.rawCarCount > 0) return `Feed activo (${item.rawCarCount} mensajes), pero ninguno pasó el filtro de mundo/vehículo.`;
  if (item.feedReady) return 'Feed listo; esperando datos del vehículo. El puente volverá a suscribirse automáticamente.';
  return 'Puente inyectado; esperando confirmación del feed de Revived.';
}
function refreshStatus() {
  chrome.runtime.sendMessage({ type: 'NFSU2_GET_BRIDGE_STATUS' }, response => {
    if (chrome.runtime.lastError || !response) return;
    const statuses = (response.statuses || []).sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0));
    status.textContent = describeBridge(statuses[0]);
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
