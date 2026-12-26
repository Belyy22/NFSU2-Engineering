const status = document.getElementById('status');
const pairButton = document.getElementById('pair');
const pairingCode = document.getElementById('pairingCode');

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
    if (!response.ok || !data.token) {
      throw new Error(data.error || `HTTP ${response.status}`);
    }
    await chrome.storage.local.set({ bridgeToken: data.token });
    pairingCode.value = '';
    status.textContent = 'Emparejamiento completado. El token quedó guardado en este perfil. El servidor aceptó el código.';
    document.getElementById('version').textContent = 'Servicio local: emparejamiento confirmado';
  } catch (error) {
    status.textContent = String(error);
  } finally {
    pairButton.disabled = false;
  }
});

document.getElementById('reconnect').addEventListener('click', () => {
  const button = document.getElementById('reconnect');

  status.textContent = 'Buscando pestañas de NFSU2…';
  button.disabled = true;
  button.textContent = 'Buscando…';

  chrome.runtime.sendMessage(
    { type: 'NFSU2_RECONNECT_ACTIVE_TAB' },
    response => {
      button.disabled = false;
      button.textContent = 'Conectar pestaña de NFSU2 abierta';

      if (chrome.runtime.lastError) {
        status.textContent =
          'Error de comunicación: ' + chrome.runtime.lastError.message;
        return;
      }

      if (!response) {
        status.textContent = 'El servicio de extensión no respondió.';
        return;
      }

      if (response.ok) {
        const count = response.injected ?? 1;
        status.textContent =
          count === 1
            ? 'Puente conectado. La captura debería comenzar si el juego está en el mundo.'
            : `Puente conectado en ${count} pestañas. La captura debería comenzar si el juego está en el mundo.`;
        return;
      }

      status.textContent = response.error || 'No se pudo conectar.';
    }
  );
});

