// Postinstall helper: installs frontend dependencies when the root package is installed.
// Set JARVIS_SKIP_FRONTEND_INSTALL=1 to skip.
const { spawnSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

if (process.env.JARVIS_SKIP_FRONTEND_INSTALL === '1') process.exit(0);
const dir = path.join(__dirname, '..', 'frontend');
if (!fs.existsSync(path.join(dir, 'node_modules'))) {
  const npm = process.platform === 'win32' ? 'npm.cmd' : 'npm';
  const r = spawnSync(npm, ['install', '--no-audit', '--no-fund'], { cwd: dir, stdio: 'inherit' });
  process.exit(r.status ?? 0);
}
