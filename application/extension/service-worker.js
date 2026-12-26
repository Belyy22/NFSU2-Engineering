
const LOCAL_URL = 'http://127.0.0.1:8765/api/ingest';
const LOCAL_ROUTE_URL = 'http://127.0.0.1:8765/api/route';
const TOKEN_STORAGE_KEY = 'bridgeToken';
const GAME_PATTERNS = [
  'https://nfsu2.xyz/*',
  'https://www.nfsu2.xyz/*'
];

async function postAuthenticated(url, payload) {
  const stored = await chrome.storage.local.get(TOKEN_STORAGE_KEY);
  const token = stored[TOKEN_STORAGE_KEY];
  if (!token) {
    throw new Error('Emparejá la extensión desde su ventana emergente.');
  }

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Bridge-Token': token
    },
    body: JSON.stringify(payload),
    cache: 'no-store'
  });
  let data = {};
  try {
    data = await response.json();
  } catch {}
  return { response, data };
}

function isGameUrl(url) {
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'https:' &&
      ['nfsu2.xyz', 'www.nfsu2.xyz'].includes(parsed.hostname);
  } catch {
    return false;
  }
}

async function injectIntoTab(tabId) {
  try {
    await chrome.scripting.executeScript({
      target: { tabId },
      files: ['bridge.js']
    });
    return true;
  } catch (error) {
    console.warn(
      'NFSU2 Engineering: no se pudo inyectar en la pestaña',
      tabId,
      error
    );
    return false;
  }
}

async function scanOpenGameTabs() {
  try {
    const tabs = await chrome.tabs.query({ url: GAME_PATTERNS });

    for (const tab of tabs) {
      if (Number.isInteger(tab.id)) {
        await injectIntoTab(tab.id);
      }
    }

    return tabs;
  } catch (error) {
    console.warn('NFSU2 Engineering: error buscando pestañas:', error);
    return [];
  }
}

function scheduleTabScan() {
  chrome.alarms.create('nfsu2-tab-scan', {
    periodInMinutes: 0.5
  });
}

chrome.runtime.onInstalled.addListener(() => {
  scheduleTabScan();
  scanOpenGameTabs();
});

chrome.runtime.onStartup.addListener(() => {
  scheduleTabScan();
  scanOpenGameTabs();
});

chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name === 'nfsu2-tab-scan') {
    scanOpenGameTabs();
  }
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && isGameUrl(tab?.url || '')) {
    injectIntoTab(tabId);
  }
});

chrome.tabs.onActivated.addListener(async ({ tabId }) => {
  try {
    const tab = await chrome.tabs.get(tabId);

    if (isGameUrl(tab?.url || '')) {
      injectIntoTab(tabId);
    }
  } catch {}
});

async function reconnectGameTabs() {
  const tabs = await chrome.tabs.query({ url: GAME_PATTERNS });

  if (!tabs.length) {
    return {
      ok: false,
      injected: 0,
      error: 'No se encontró ninguna pestaña abierta de NFSU2 Online.'
    };
  }

  let injected = 0;

  for (const tab of tabs) {
    if (!Number.isInteger(tab.id)) continue;

    const success = await injectIntoTab(tab.id);
    if (success) injected++;
  }

  if (injected === 0) {
    return {
      ok: false,
      injected: 0,
      error: 'Se encontraron pestañas de NFSU2, pero Chrome no permitió inyectar el puente. Comprobá que el juego esté cargado.'
    };
  }

  return {
    ok: true,
    injected,
    found: tabs.length
  };
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type === 'NFSU2_RECONNECT_ACTIVE_TAB') {
    reconnectGameTabs()
      .then(sendResponse)
      .catch(error => {
        sendResponse({
          ok: false,
          injected: 0,
          error: 'Error al buscar NFSU2: ' + String(error)
        });
      });

    return true;
  }

  if (message?.type === 'NFSU2_ROUTE') {
    postAuthenticated(LOCAL_ROUTE_URL, message.payload || {})
      .then(({ response, data }) => sendResponse({
        ok: response.ok,
        status: response.status,
        error: data.error
      }))
      .catch(error => {
        sendResponse({ ok: false, error: String(error) });
      });

    return true;
  }

  if (message?.type === 'NFSU2_BATCH') {
    postAuthenticated(LOCAL_URL, message.payload)
      .then(({ response, data }) => {
        sendResponse({ ok: response.ok, status: response.status, data });
      })
      .catch(error => {
        sendResponse({
          ok: false,
          error: String(error)
        });
      });

    return true;
  }

  return false;
});
