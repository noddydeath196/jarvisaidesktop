'use strict';

/**
 * Secure preload bridge. The renderer runs with context isolation and no Node
 * integration; only these explicit, validated functions are exposed.
 */

const { contextBridge, ipcRenderer } = require('electron');

function subscribe(channel, callback) {
  const listener = (_event, ...args) => {
    try {
      callback(...args);
    } catch { /* ignore renderer callback errors */ }
  };
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
}

contextBridge.exposeInMainWorld('jarvis', {
  isElectron: true,
  platform: process.platform,
  versions: {
    app: process.env.JARVIS_APP_VERSION || '2.0.0',
    electron: process.versions.electron || '',
    chrome: process.versions.chrome || '',
  },
  getBackend: () => ipcRenderer.invoke('backend:info'),
  window: {
    minimize: () => ipcRenderer.send('window:minimize'),
    toggleMaximize: () => ipcRenderer.send('window:toggle-maximize'),
    close: () => ipcRenderer.send('window:close'),
    setAlwaysOnTop: (value) => ipcRenderer.invoke('window:set-always-on-top', Boolean(value)),
    setFullScreen: (value) => ipcRenderer.invoke('window:set-fullscreen', Boolean(value)),
    setOpacity: (value) => ipcRenderer.invoke('window:set-opacity', Number(value)),
    setCompact: (value) => ipcRenderer.invoke('window:set-compact', Boolean(value)),
  },
  app: {
    openLogs: () => ipcRenderer.invoke('app:open-logs'),
    restartBackend: () => ipcRenderer.invoke('app:restart-backend'),
    checkForUpdates: () => ipcRenderer.invoke('app:check-updates'),
    openExternal: (url) => ipcRenderer.invoke('app:open-external', String(url || '')),
    getAutostart: () => ipcRenderer.invoke('app:get-autostart'),
    setAutostart: (enabled) => ipcRenderer.invoke('app:set-autostart', Boolean(enabled)),
    showNotification: (title, body) => ipcRenderer.invoke('app:notify', String(title || ''), String(body || '')),
    onGlobalPTT: (callback) => subscribe('global-ptt', callback),
    onTrayCommand: (callback) => subscribe('tray-command', callback),
  },
});
