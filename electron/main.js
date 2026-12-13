// Desktop shell: starts dashboard/server.py (unless it is already running), shows it in its own window, stops it on quit.
const { app, BrowserWindow, shell } = require('electron');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

const PORT = 8765, URL = `http://127.0.0.1:${PORT}/`;
// Packaged: the project folder is recorded in Resources/root.txt by build/package.sh (the app launches the project's server, it does not bundle it).
const ROOT = app.isPackaged ? fs.readFileSync(path.join(process.resourcesPath, 'root.txt'), 'utf8').trim() : path.join(__dirname, '..');
const SERVER = path.join(ROOT, 'dashboard', 'server.py');
let child = null, win = null;

const up = () => new Promise(ok => http.get(URL, r => { r.resume(); ok(true); }).on('error', () => ok(false)));

async function ensureServer() {
  if (await up()) return;  // someone already runs it (e.g. started from a terminal): just attach
  // Finder launches apps with a bare PATH, so add Homebrew's
  child = spawn('python3', [SERVER], { stdio: 'ignore', env: { ...process.env, PATH: `/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}` } });
  for (let i = 0; i < 60 && !(await up()); i++) await new Promise(r => setTimeout(r, 250));
}

async function createWindow() {
  await ensureServer();
  win = new BrowserWindow({ width: 1320, height: 920, title: 'Local Agency', backgroundColor: '#1a1c2c', autoHideMenuBar: true });
  win.webContents.setWindowOpenHandler(({ url }) => { shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith(URL)) { e.preventDefault(); shell.openExternal(url); } });
  win.webContents.on('did-finish-load', () => console.log('loaded', win.webContents.getTitle()));
  win.loadURL(URL);
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { if (win) { win.isMinimized() && win.restore(); win.focus(); } });
  app.whenReady().then(createWindow);
  app.on('window-all-closed', () => app.quit());
  app.on('before-quit', () => { if (child) child.kill(); });
  for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => app.quit());
}
