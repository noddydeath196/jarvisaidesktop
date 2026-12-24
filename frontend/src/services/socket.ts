/** Authenticated WebSocket client with bounded automatic reconnection. */

export type SocketStatus = 'connecting' | 'open' | 'closed' | 'reconnecting';

export class JarvisSocket {
  private ws: WebSocket | null = null;
  private url: string;
  private onMessage: (msg: Record<string, unknown>) => void;
  private onStatus: (status: SocketStatus, attempt?: number) => void;
  private reconnectAttempt = 0;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private closedByUser = false;

  constructor(url: string, onMessage: (msg: Record<string, unknown>) => void, onStatus: (status: SocketStatus, attempt?: number) => void) {
    this.url = url;
    this.onMessage = onMessage;
    this.onStatus = onStatus;
  }

  connect() {
    this.closedByUser = false;
    this.open();
  }

  private open() {
    this.clearTimers();
    this.onStatus(this.reconnectAttempt > 0 ? 'reconnecting' : 'connecting', this.reconnectAttempt);
    try {
      this.ws = new WebSocket(this.url);
    } catch {
      this.scheduleReconnect();
      return;
    }
    this.ws.onopen = () => {
      this.reconnectAttempt = 0;
      this.onStatus('open');
      this.pingTimer = window.setInterval(() => this.send({ type: 'ping' }), 20000);
    };
    this.ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(String(ev.data));
        if (msg && typeof msg === 'object') this.onMessage(msg as Record<string, unknown>);
      } catch {
        /* ignore malformed frames */
      }
    };
    this.ws.onclose = () => {
      this.clearTimers();
      if (this.closedByUser) {
        this.onStatus('closed');
        return;
      }
      this.scheduleReconnect();
    };
    this.ws.onerror = () => {
      try {
        this.ws?.close();
      } catch {
        /* ignore */
      }
    };
  }

  private scheduleReconnect() {
    // Bounded exponential backoff: 1s, 2s, 4s, 8s, then stay at 8s.
    if (this.reconnectAttempt >= 30) {
      this.onStatus('closed');
      return;
    }
    this.reconnectAttempt += 1;
    const delay = Math.min(8000, 1000 * 2 ** Math.min(3, this.reconnectAttempt - 1));
    this.onStatus('reconnecting', this.reconnectAttempt);
    this.reconnectTimer = window.setTimeout(() => this.open(), delay);
  }

  private clearTimers() {
    if (this.reconnectTimer) window.clearTimeout(this.reconnectTimer);
    if (this.pingTimer) window.clearInterval(this.pingTimer);
    this.reconnectTimer = null;
    this.pingTimer = null;
  }

  send(msg: Record<string, unknown>): boolean {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(msg));
      return true;
    }
    return false;
  }

  close() {
    this.closedByUser = true;
    this.clearTimers();
    try {
      this.ws?.close();
    } catch {
      /* ignore */
    }
    this.ws = null;
  }

  get isOpen() {
    return !!this.ws && this.ws.readyState === WebSocket.OPEN;
  }
}
