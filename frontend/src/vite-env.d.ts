/// <reference types="vite/client" />

export interface JarvisBridge {
  isElectron: boolean;
  platform: string;
  versions: { app: string; electron: string; chrome: string };
  getBackend(): Promise<{ baseUrl: string; token: string }>;
  window: {
    minimize(): void;
    toggleMaximize(): void;
    close(): void;
    setAlwaysOnTop(value: boolean): Promise<boolean>;
    setFullScreen(value: boolean): Promise<boolean>;
    setOpacity(value: number): Promise<void>;
    setCompact(value: boolean): Promise<void>;
  };
  app: {
    openLogs(): Promise<void>;
    restartBackend(): Promise<{ success: boolean; error?: string }>;
    checkForUpdates(): Promise<{ available: boolean; version?: string; message?: string }>;
    openExternal(url: string): Promise<void>;
    getAutostart(): Promise<boolean>;
    setAutostart(enabled: boolean): Promise<boolean>;
    showNotification(title: string, body: string): Promise<void>;
    onGlobalPTT(callback: () => void): () => void;
    onTrayCommand(callback: (command: string) => void): () => void;
  };
}

declare global {
  interface Window {
    jarvis?: JarvisBridge;
  }
}
