import { spawn, spawnSync } from 'node:child_process'
import http from 'node:http'

const PORT = 5173
const URL = `http://127.0.0.1:${PORT}/`

function isServerUp() {
  return new Promise((resolve) => {
    const req = http.get(URL, (res) => {
      res.resume()
      resolve(res.statusCode >= 200 && res.statusCode < 500)
    })
    req.on('error', () => resolve(false))
    req.setTimeout(1000, () => {
      req.destroy()
      resolve(false)
    })
  })
}

async function waitForServer(timeoutMs = 30000) {
  const start = Date.now()
  while (Date.now() - start < timeoutMs) {
    if (await isServerUp()) return true
    await new Promise((r) => setTimeout(r, 250))
  }
  return false
}

function killProcessTree(pid) {
  if (!pid) return
  if (process.platform === 'win32') {
    spawnSync('taskkill', ['/pid', String(pid), '/T', '/F'], { stdio: 'ignore' })
  } else {
    try {
      process.kill(pid, 'SIGTERM')
    } catch {
      // ignore if already exited
    }
  }
}

const alreadyRunning = await isServerUp()
let viteProc = null

if (!alreadyRunning) {
  viteProc = spawn('node', ['node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', String(PORT)], {
    stdio: 'ignore',
    windowsHide: true,
  })
  const ready = await waitForServer(30000)
  if (!ready) {
    killProcessTree(viteProc.pid)
    console.error('Timed out waiting for Vite dev server on port', PORT)
    process.exit(1)
  }
}

const extraArgs = process.argv.slice(2)
const pw = spawn('node', ['node_modules/@playwright/test/cli.js', 'test', ...extraArgs], {
  stdio: 'inherit',
  env: { ...process.env, PW_EXTERNAL_SERVER: '1' },
})

const exitCode = await new Promise((resolve) => {
  pw.on('exit', (code) => resolve(code ?? 1))
  pw.on('error', () => resolve(1))
})

if (viteProc) {
  killProcessTree(viteProc.pid)
}

process.exit(exitCode)
