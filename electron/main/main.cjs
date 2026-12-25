'use strict';

/**
 * J.A.R.V.I.S. Electron main process.
 * - Single-instance protection
 * - Frameless holographic window
 * - Hidden backend process supervision (no console windows)
 * - System tray, global push-to-talk shortcut, login item
 * - Secure IPC (context isolation, no nodeIntegration, validated channels)
 */

const { app, BrowserWindow, Tray, Menu, Notification, globalShortcut, ipcMain, nativeImage, screen, shell } = require('electron');
const fs = require('node:fs');
const path = require('node:path');
const { BackendService } = require('../services/backend.cjs');

const APP_NAME = 'JARVIS AI Desktop Assistant';
const APP_VERSION = '2.0.0';
const PRODUCT = 'JARVIS';
const DEFAULT_WIDTH = 1440;
const DEFAULT_HEIGHT = 900;
const MIN_WIDTH = 1100;
const MIN_HEIGHT = 680;

// Data directory follows Windows conventions: %LOCALAPPDATA%\JARVIS
function resolveDataDir() {
  if (process.platform === 'win32') {
    const base = process.env.LOCALAPPDATA || path.join(app.getPath('home'), 'AppData', 'Local');
    return path.join(base, 'JARVIS');
  }
  return path.join(app.getPath('userData'), 'JARVIS');
}

const DATA_DIR = process.env.JARVIS_DATA_DIR || resolveDataDir();
process.env.JARVIS_DATA_DIR = DATA_DIR;
process.env.JARVIS_APP_VERSION = APP_VERSION;

let mainWindow = null;
let tray = null;
let backend = null;
let backendInfo = null;
let backendReady = null;
let isQuitting = false;
let allowClose = false;
let normalBounds = null;
let compactMode = false;
let backendStatus = { status: 'starting', detail: 'Starting', port: null };

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      if (!mainWindow.isVisible()) mainWindow.show();
      mainWindow.focus();
    }
  });
}

function settingsFile() {
  return path.join(DATA_DIR, 'config', 'settings.json');
}

function readSettings() {
  try {
    return JSON.parse(fs.readFileSync(settingsFile(), 'utf-8'));
  } catch {
    return {};
  }
}

function writeSettingsPatch(section, key, value) {
  try {
    const p = settingsFile();
    const data = readSettings();
    if (!data[section]) data[section] = {};
    data[section][key] = value;
    fs.mkdirSync(path.dirname(p), { recursive: true });
    fs.writeFileSync(p, JSON.stringify(data, null, 2), 'utf-8');
  } catch { /* backend will also persist the setting */ }
}

function logDir() {
  return path.join(DATA_DIR, 'logs');
}

function iconPath() {
  const candidates = [
    path.join(process.resourcesPath || '', 'icons', 'icon.png'),
    path.join(__dirname, '..', '..', 'resources', 'icons', 'icon.png'),
    path.join(__dirname, '..', '..', 'resources', 'icons', 'icon.ico'),
  ];
  return candidates.find((p) => p && fs.existsSync(p)) || null;
}

function isTrustedSender(event) {
  return !!mainWindow && event.sender === mainWindow.webContents;
}

function createWindow() {
  const icon = iconPath();
  const primary = screen.getPrimaryDisplay();
  const work = primary.workAreaSize;
  const width = Math.min(DEFAULT_WIDTH, Math.max(MIN_WIDTH, work.width - 40));
  const height = Math.min(DEFAULT_HEIGHT, Math.max(MIN_HEIGHT, work.height - 40));

  mainWindow = new BrowserWindow({
    width,
    height,
    minWidth: MIN_WIDTH,
    minHeight: MIN_HEIGHT,
    show: false,
    frame: false,
    backgroundColor: '#030B16',
    title: APP_NAME,
    icon: icon || undefined,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, '..', 'preload', 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      spellcheck: false,
      backgroundThrottling: false,
    },
  });

  mainWindow.once('ready-to-show', () => {
    const startHidden = process.argv.includes('--hidden');
    if (!startHidden) {
      mainWindow.show();
      mainWindow.focus();
    }
  });

  // Prevent navigation and new windows; open external http(s) links in the default browser.
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//i.test(url)) shell.openExternal(url).catch(() => undefined);
    return { action: 'deny' };
  });
  mainWindow.webContents.on('will-navigate', (event, url) => {
    const devUrl = process.env.JARVIS_DEV_URL;
    if (devUrl && url.startsWith(devUrl)) return;
    if (url.startsWith('file://')) return;
    event.preventDefault();
    if (/^https?:\/\//i.test(url)) shell.openExternal(url).catch(() => undefined);
  });

  // Minimize to tray on close when enabled.
  mainWindow.on('close', (event) => {
    if (isQuitting || allowClose) return;
    const minimizeToTray = readSettings()?.general?.minimize_to_tray !== false;
    if (minimizeToTray && tray) {
      event.preventDefault();
      mainWindow.hide();
      return;
    }
    isQuitting = true;
    app.quit();
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  const devUrl = process.env.JARVIS_DEV_URL;
  if (devUrl) {
    mainWindow.loadURL(devUrl);
  } else {
    const indexFile = path.join(__dirname, '..', '..', 'frontend', 'dist', 'index.html');
    mainWindow.loadFile(indexFile).catch((err) => {
      console.error('Failed to load frontend:', err);
    });
  }
}

function createTray() {
  const icon = iconPath();
  if (!icon) return;
  try {
    tray = new Tray(nativeImage.createFromPath(icon).resize({ width: 20, height: 20 }));
    tray.setToolTip('J.A.R.V.I.S. — ClickLytics');
    const menu = Menu.buildFromTemplate([
      { label: 'Open JARVIS', click: () => showWindow() },
      { label: 'Command Center', click: () => sendTray('command-center') },
      { type: 'separator' },
      { label: 'Push to talk', click: () => sendTray('ptt') },
      { label: 'Sleep / Wake', click: () => sendTray('sleep') },
      { label: 'Settings', click: () => sendTray('settings') },
      { type: 'separator' },
      {
        label: 'Quit JARVIS',
        click: () => {
          isQuitting = true;
          app.quit();
        },
      },
    ]);
    tray.setContextMenu(menu);
    tray.on('click', () => showWindow());
    tray.on('double-click', () => showWindow());
  } catch (err) {
    console.error('Tray setup failed:', err.message);
  }
}

function showWindow() {
  if (!mainWindow) return;
  if (!mainWindow.isVisible()) mainWindow.show();
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.focus();
}

function sendTray(command) {
  showWindow();
  if (mainWindow) mainWindow.webContents.send('tray-command', command);
}

function registerGlobalShortcuts() {
  try {
    globalShortcut.register('CommandOrControl+Shift+Space', () => {
      showWindow();
      if (mainWindow) mainWindow.webContents.send('global-ptt');
    });
  } catch { /* shortcut not available; push-to-talk still works in-app */ }
}

function setupIpc() {
  ipcMain.handle('backend:info', async (event) => {
    if (!isTrustedSender(event)) return null;
    // The window can load before the backend is ready. Wait for startup so the
    // renderer does not get an empty address and fail to connect.
    if (!backendInfo && backendReady) {
      try { await backendReady; } catch { /* backend failed; reported below */ }
    }
    if (!backendInfo) return { baseUrl: '', token: '' };
    return { baseUrl: backendInfo.baseUrl, token: backendInfo.token };
  });

  ipcMain.on('window:minimize', (event) => {
    if (isTrustedSender(event) && mainWindow) mainWindow.minimize();
  });
  ipcMain.on('window:toggle-maximize', (event) => {
    if (!isTrustedSender(event) || !mainWindow) return;
    if (mainWindow.isMaximized()) mainWindow.unmaximize();
    else mainWindow.maximize();
  });
  ipcMain.on('window:close', (event) => {
    if (isTrustedSender(event) && mainWindow) mainWindow.close();
  });
  ipcMain.handle('window:set-always-on-top', (event, value) => {
    if (!isTrustedSender(event) || !mainWindow) return false;
    mainWindow.setAlwaysOnTop(Boolean(value));
    return mainWindow.isAlwaysOnTop();
  });
  ipcMain.handle('window:set-fullscreen', (event, value) => {
    if (!isTrustedSender(event) || !mainWindow) return false;
    mainWindow.setFullScreen(Boolean(value));
    return mainWindow.isFullScreen();
  });
  ipcMain.handle('window:set-opacity', (event, value) => {
    if (!isTrustedSender(event) || !mainWindow) return;
    const opacity = Math.max(0.55, Math.min(1, Number(value) || 1));
    try {
      mainWindow.setOpacity(opacity);
    } catch { /* not supported on this platform */ }
  });
  ipcMain.handle('window:set-compact', (event, value) => {
    if (!isTrustedSender(event) || !mainWindow) return false;
    compactMode = Boolean(value);
    if (compactMode) {
      if (!mainWindow.isMaximized()) normalBounds = mainWindow.getBounds();
      if (mainWindow.isMaximized()) mainWindow.unmaximize();
      mainWindow.setMinimumSize(520, 620);
      const b = mainWindow.getBounds();
      mainWindow.setBounds({ x: b.x, y: b.y, width: 600, height: 860 });
    } else {
      mainWindow.setMinimumSize(MIN_WIDTH, MIN_HEIGHT);
      if (normalBounds) mainWindow.setBounds(normalBounds);
      else mainWindow.setSize(DEFAULT_WIDTH, DEFAULT_HEIGHT);
      normalBounds = null;
    }
    return compactMode;
  });

  ipcMain.handle('app:open-logs', async (event) => {
    if (!isTrustedSender(event)) return;
    fs.mkdirSync(logDir(), { recursive: true });
    await shell.openPath(logDir());
  });
  ipcMain.handle('app:restart-backend', async (event) => {
    if (!isTrustedSender(event)) return { success: false, error: 'Unauthorized' };
    try {
      const info = await backend.restart();
      backendInfo = { baseUrl: info.baseUrl, token: info.token };
      return { success: true };
    } catch (err) {
      return { success: false, error: err instanceof Error ? err.message : String(err) };
    }
  });
  ipcMain.handle('app:check-updates', async (event) => {
    if (!isTrustedSender(event)) return { available: false };
    return { available: false, version: APP_VERSION, message: 'This build does not include an update server. Download new releases from the ClickLytics channel.' };
  });
  ipcMain.handle('app:open-external', async (event, url) => {
    if (!isTrustedSender(event)) return;
    if (typeof url === 'string' && /^https?:\/\//i.test(url)) await shell.openExternal(url);
  });
  ipcMain.handle('app:get-autostart', (event) => {
    if (!isTrustedSender(event)) return false;
    try {
      return app.getLoginItemSettings().openAtLogin;
    } catch {
      return false;
    }
  });
  ipcMain.handle('app:set-autostart', (event, enabled) => {
    if (!isTrustedSender(event)) return false;
    try {
      app.setLoginItemSettings({ openAtLogin: Boolean(enabled), path: process.execPath, args: ['--hidden'] });
      writeSettingsPatch('general', 'start_with_windows', Boolean(enabled));
      return app.getLoginItemSettings().openAtLogin;
    } catch {
      return false;
    }
  });
  ipcMain.handle('app:notify', (event, title, body) => {
    if (!isTrustedSender(event)) return;
    try {
      if (Notification.isSupported()) {
        new Notification({ title: String(title).slice(0, 80), body: String(body).slice(0, 300), icon: iconPath() || undefined }).show();
      }
    } catch { /* ignore */ }
  });
}

function broadcastBackendStatus(info) {
  backendStatus = info;
  if (mainWindow && !mainWindow.isDestroyed()) {
    try {
      mainWindow.webContents.send('backend:status', info);
    } catch { /* ignore */ }
  }
}

async function startBackend() {
  backend = new BackendService({
    dataDir: DATA_DIR,
    logDir: logDir(),
    onStatus: (info) => broadcastBackendStatus(info),
  });
  try {
    const info = await backend.start();
    backendInfo = { baseUrl: info.baseUrl, token: info.token };
    return info;
  } catch (err) {
    backendInfo = null;
    broadcastBackendStatus({ status: 'error', detail: err instanceof Error ? err.message : String(err), port: backend.port });
    throw err;
  }
}

app.whenReady().then(async () => {
  app.setName(PRODUCT);
  app.setAppUserModelId('com.clicklytics.jarvis');
  if (process.platform === 'win32') Menu.setApplicationMenu(null);
  fs.mkdirSync(DATA_DIR, { recursive: true });

  setupIpc();
  createTray();
  registerGlobalShortcuts();

  // We hold the single-instance lock, so any running jarvis-backend.exe is a
  // leftover from an earlier session. Stop it to free its port before start.
  if (process.platform === 'win32') {
    try {
      require('node:child_process').spawnSync('taskkill', ['/f', '/im', 'jarvis-backend.exe'], { windowsHide: true, timeout: 5000 });
    } catch { /* none running */ }
  }

  // Start the backend in parallel with creating the window so launch feels fast.
  backendReady = startBackend().catch((err) => {
    console.error('Backend failed to start:', err.message);
    return null;
  });
  createWindow();
  await backendReady;

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
    else showWindow();
  });
});

app.on('before-quit', () => {
  isQuitting = true;
});

app.on('will-quit', async (event) => {
  globalShortcut.unregisterAll();
  if (backend && backend.status !== 'stopped') {
    // Stop the backend synchronously enough to avoid orphaned processes.
    try {
      if (backend.proc && process.platform === 'win32' && backend.proc.pid) {
        require('node:child_process').spawnSync('taskkill', ['/pid', String(backend.proc.pid), '/T', '/F'], { windowsHide: true, timeout: 5000 });
      }
    } catch { /* ignore */ }
  }
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    if (!tray || isQuitting) app.quit();
  }
});

// Guarantee cleanup of the backend even on unexpected exit paths.
process.on('exit', () => {
  try {
    if (backend && backend.proc && backend.proc.pid && process.platform === 'win32') {
      require('node:child_process').spawnSync('taskkill', ['/pid', String(backend.proc.pid), '/T', '/F'], { windowsHide: true, timeout: 4000 });
    }
  } catch { /* ignore */ }
});
