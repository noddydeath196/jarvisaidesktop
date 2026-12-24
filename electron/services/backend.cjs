'use strict';

/**
 * Backend lifecycle manager. Starts the bundled (or development) Python
 * backend on a free loopback port with a per-launch token, verifies it with a
 * real health check, supervises it, restarts it with bounded attempts and
 * guarantees that no orphaned process survives shutdown.
 */

const { app } = require('electron');
const { spawn, spawnSync } = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const http = require('node:http');
const net = require('node:net');
const path = require('node:path');

const MAX_RESTARTS = 3;
const START_TIMEOUT_MS = 45000;
const HEALTH_INTERVAL_MS = 2000;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function isPortFree(port) {
  return new Promise((resolve) => {
    const srv = net.createServer();
    srv.once('error', () => resolve(false));
    srv.once('listening', () => srv.close(() => resolve(true)));
    srv.listen(port, '127.0.0.1');
  });
}

async function pickPort() {
  if (await isPortFree(8765)) return 8765;
  for (let i = 0; i < 20; i++) {
    const p = 8800 + Math.floor(Math.random() * 800);
    if (await isPortFree(p)) return p;
  }
  return 0; // Let the OS pick
}

function httpJson(url, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: timeoutMs }, (res) => {
      let body = '';
      res.on('data', (c) => { body += c; });
      res.on('end', () => {
        try {
          resolve({ ok: res.statusCode === 200, status: res.statusCode, json: JSON.parse(body) });
        } catch {
          resolve({ ok: false, status: res.statusCode, json: null });
        }
      });
    });
    req.on('timeout', () => {
      req.destroy();
      resolve({ ok: false, status: 0, json: null });
    });
    req.on('error', () => resolve({ ok: false, status: 0, json: null }));
  });
}

class BackendService {
  constructor({ dataDir, logDir, onStatus }) {
    this.dataDir = dataDir;
    this.logDir = logDir;
    this.onStatus = onStatus || (() => {});
    this.proc = null;
    this.port = null;
    this.token = null;
    this.stopping = false;
    this.manualStop = false;
    this.restartCount = 0;
    this.healthTimer = null;
    this.lastError = null;
    this.logStream = null;
    this.status = 'stopped';
  }

  get baseUrl() {
    return `http://127.0.0.1:${this.port}`;
  }

  _setStatus(status, detail) {
    this.status = status;
    this.onStatus({ status, detail, port: this.port });
  }

  _resolveCommand() {
    const isDev = !app.isPackaged;
    if (isDev) {
      const backendDir = path.join(__dirname, '..', '..', 'backend');
      const entry = path.join(backendDir, 'jarvis', '__main__.py');
      if (fs.existsSync(entry)) {
        const candidates = [];
        if (process.env.JARVIS_PYTHON) candidates.push(process.env.JARVIS_PYTHON);
        const venvPy = process.platform === 'win32'
          ? path.join(backendDir, '..', '.venv', 'Scripts', 'python.exe')
          : path.join(backendDir, '..', '.venv', 'bin', 'python');
        if (fs.existsSync(venvPy)) candidates.push(venvPy);
        candidates.push(process.platform === 'win32' ? 'python' : 'python3');
        const python = candidates.find((c) => {
          if (c.includes(path.sep) || c.includes('/')) return fs.existsSync(c);
          const r = spawnSync(c, ['--version'], { windowsHide: true });
          return r.status === 0;
        });
        if (!python) throw new Error('Python 3.11+ was not found for development mode.');
        return { command: python, args: ['-m', 'jarvis', '--host', '127.0.0.1', '--port', String(this.port)], cwd: backendDir };
      }
    }
    const exe = path.join(process.resourcesPath, 'backend', 'jarvis-backend.exe');
    if (!fs.existsSync(exe)) {
      throw new Error('The bundled JARVIS backend is missing. Repair or reinstall the application.');
    }
    return { command: exe, args: ['--host', '127.0.0.1', '--port', String(this.port)], cwd: path.dirname(exe) };
  }

  async start() {
    this.manualStop = false;
    this.stopping = false;
    this.lastError = null;
    this._setStatus('starting', 'Selecting a local port');
    try {
      if (!this.port) this.port = await pickPort();
      this.token = crypto.randomBytes(32).toString('hex');
      const cmd = this._resolveCommand();

      fs.mkdirSync(this.logDir, { recursive: true });
      const logPath = path.join(this.logDir, 'backend-process.log');
      try {
        this.logStream = fs.createWriteStream(logPath, { flags: 'a' });
      } catch {
        this.logStream = null;
      }

      const env = {
        ...process.env,
        JARVIS_TOKEN: this.token,
        JARVIS_PORT: String(this.port),
        JARVIS_DATA_DIR: this.dataDir,
        PYTHONUNBUFFERED: '1',
        PYTHONIOENCODING: 'utf-8',
      };
      delete env.ELECTRON_RUN_AS_NODE;

      this._setStatus('starting', 'Starting the local engine');
      this.proc = spawn(cmd.command, cmd.args, {
        cwd: cmd.cwd,
        env,
        windowsHide: true,
        stdio: ['ignore', 'pipe', 'pipe'],
      });
      this.proc.stdout?.on('data', (d) => this._writeLog(d));
      this.proc.stderr?.on('data', (d) => this._writeLog(d));
      this.proc.on('error', (err) => {
        this.lastError = `Could not start backend: ${err.message}`;
        this._writeLog(`[spawn error] ${err.message}\n`);
      });
      this.proc.on('exit', (code, signal) => {
        this._writeLog(`[backend exited] code=${code} signal=${signal}\n`);
        this.proc = null;
        this._stopHealthLoop();
        if (this.stopping || this.manualStop) {
          this._setStatus('stopped', 'Stopped');
          return;
        }
        this.lastError = `Backend exited unexpectedly (code ${code ?? 'unknown'}, signal ${signal ?? 'none'}).`;
        this._handleCrash();
      });

      const healthy = await this.waitForHealth(START_TIMEOUT_MS);
      if (!healthy) {
        throw new Error(this.lastError || 'The backend did not pass its health check in time.');
      }
      this.restartCount = 0;
      this._setStatus('ready', 'Backend healthy');
      this._startHealthLoop();
      return { port: this.port, token: this.token, baseUrl: this.baseUrl };
    } catch (err) {
      this.lastError = err instanceof Error ? err.message : String(err);
      this._setStatus('error', this.lastError);
      await this.stop();
      throw err;
    }
  }

  _writeLog(chunk) {
    try {
      if (this.logStream) this.logStream.write(chunk);
    } catch { /* ignore */ }
  }

  async waitForHealth(timeoutMs) {
    const started = Date.now();
    while (Date.now() - started < timeoutMs) {
      if (!this.proc) return false;
      const r = await httpJson(`${this.baseUrl}/api/health`, 1200);
      if (r.ok && r.json && r.json.status === 'ok' && r.json.version) return true;
      await sleep(300);
    }
    return false;
  }

  _startHealthLoop() {
    this._stopHealthLoop();
    this.healthTimer = setInterval(async () => {
      if (this.stopping || !this.proc) return;
      const r = await httpJson(`${this.baseUrl}/api/health`, 2500);
      if (!r.ok) {
        const failCount = (this._failCount = (this._failCount || 0) + 1);
        if (failCount >= 2) {
          this._failCount = 0;
          this.lastError = 'Backend health check failed.';
          this._restartCrashedProcess();
        }
      } else {
        this._failCount = 0;
      }
    }, HEALTH_INTERVAL_MS);
  }

  _stopHealthLoop() {
    if (this.healthTimer) clearInterval(this.healthTimer);
    this.healthTimer = null;
    this._failCount = 0;
  }

  async _restartCrashedProcess() {
    if (this.stopping || this.manualStop) return;
    await this._killProcess();
    this._handleCrash();
  }

  async _handleCrash() {
    if (this.stopping || this.manualStop) return;
    if (this.restartCount >= MAX_RESTARTS) {
      this._setStatus('error', this.lastError || 'The backend stopped repeatedly. Use Diagnostics > Repair.');
      return;
    }
    this.restartCount += 1;
    this._setStatus('restarting', `Restarting backend (attempt ${this.restartCount} of ${MAX_RESTARTS})`);
    await sleep(600 * this.restartCount);
    if (this.stopping || this.manualStop) return;
    try {
      const cmd = this._resolveCommand();
      this.token = crypto.randomBytes(32).toString('hex');
      const env = {
        ...process.env,
        JARVIS_TOKEN: this.token,
        JARVIS_PORT: String(this.port),
        JARVIS_DATA_DIR: this.dataDir,
        PYTHONUNBUFFERED: '1',
        PYTHONIOENCODING: 'utf-8',
      };
      delete env.ELECTRON_RUN_AS_NODE;
      this.proc = spawn(cmd.command, cmd.args, { cwd: cmd.cwd, env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
      this.proc.stdout?.on('data', (d) => this._writeLog(d));
      this.proc.stderr?.on('data', (d) => this._writeLog(d));
      this.proc.on('exit', (code, signal) => {
        this._writeLog(`[backend exited] code=${code} signal=${signal}\n`);
        this.proc = null;
        this._stopHealthLoop();
        if (!this.stopping && !this.manualStop) {
          this.lastError = `Backend exited unexpectedly (code ${code ?? 'unknown'}).`;
          this._handleCrash();
        } else {
          this._setStatus('stopped', 'Stopped');
        }
      });
      const ok = await this.waitForHealth(START_TIMEOUT_MS);
      if (ok) {
        this._setStatus('ready', `Backend recovered (attempt ${this.restartCount})`);
        this._startHealthLoop();
      } else {
        this.lastError = 'Backend recovery failed.';
        await this._handleCrash();
      }
    } catch (err) {
      this.lastError = err instanceof Error ? err.message : String(err);
      await this._handleCrash();
    }
  }

  async _killProcess() {
    const proc = this.proc;
    if (!proc || proc.killed) return;
    const pid = proc.pid;
    try {
      if (process.platform === 'win32' && pid) {
        spawnSync('taskkill', ['/pid', String(pid), '/T', '/F'], { windowsHide: true, timeout: 5000 });
      } else {
        proc.kill('SIGTERM');
      }
    } catch { /* ignore */ }
    const started = Date.now();
    while (this.proc && Date.now() - started < 4000) await sleep(100);
    if (this.proc) {
      try { this.proc.kill('SIGKILL'); } catch { /* ignore */ }
    }
    this.proc = null;
  }

  async stop() {
    this.stopping = true;
    this._stopHealthLoop();
    await this._killProcess();
    try {
      this.logStream?.end();
    } catch { /* ignore */ }
    this.logStream = null;
    this._setStatus('stopped', 'Stopped');
  }

  async restart() {
    this.manualStop = true;
    await this.stop();
    this.restartCount = 0;
    this.manualStop = false;
    this.stopping = false;
    return this.start();
  }
}

module.exports = { BackendService };
