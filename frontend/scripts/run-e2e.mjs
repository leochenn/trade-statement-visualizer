import { spawn } from 'node:child_process'
import http from 'node:http'
import net from 'node:net'
import process from 'node:process'

const host = '127.0.0.1'
const preferredPort = Number(process.env.E2E_PORT ?? '5175')
const port = process.env.E2E_PORT ? preferredPort : await findAvailablePort(preferredPort)
const baseURL = `http://${host}:${port}`
const forwardedArgs = process.argv.slice(2)

const vite = spawn(
  process.execPath,
  ['./node_modules/vite/bin/vite.js', '--host', host, '--port', String(port), '--strictPort'],
  {
    cwd: process.cwd(),
    env: process.env,
    stdio: ['ignore', 'inherit', 'inherit'],
  },
)

let stopping = false

process.on('SIGINT', async () => {
  await stopServer()
  process.exit(130)
})

process.on('SIGTERM', async () => {
  await stopServer()
  process.exit(143)
})

try {
  await waitForServer(baseURL, 120_000)
  const exitCode = await runPlaywright(baseURL, forwardedArgs)
  await stopServer()
  process.exit(exitCode)
} catch (error) {
  console.error(error instanceof Error ? error.message : error)
  await stopServer()
  process.exit(1)
}

function runPlaywright(testBaseURL, args) {
  return new Promise((resolve) => {
    const child = spawn(
      process.execPath,
      ['./node_modules/@playwright/test/cli.js', 'test', ...args],
      {
        cwd: process.cwd(),
        env: { ...process.env, E2E_BASE_URL: testBaseURL },
        stdio: 'inherit',
      },
    )
    child.on('exit', (code) => resolve(code ?? 1))
  })
}

async function waitForServer(url, timeoutMs) {
  const startedAt = Date.now()
  while (Date.now() - startedAt < timeoutMs) {
    if (vite.exitCode !== null) {
      throw new Error(`Vite exited before E2E server was ready with code ${vite.exitCode}`)
    }
    if (await canConnect(url)) {
      return
    }
    await delay(150)
  }
  throw new Error(`Timed out waiting for ${url}`)
}

function canConnect(url) {
  return new Promise((resolve) => {
    const request = http.get(url, (response) => {
      response.resume()
      resolve(response.statusCode !== undefined && response.statusCode < 500)
    })
    request.on('error', () => resolve(false))
    request.setTimeout(1000, () => {
      request.destroy()
      resolve(false)
    })
  })
}

async function findAvailablePort(startPort) {
  for (let candidate = startPort; candidate < startPort + 20; candidate += 1) {
    if (await isPortAvailable(candidate)) {
      return candidate
    }
  }
  throw new Error(`No available E2E port found from ${startPort} to ${startPort + 19}`)
}

function isPortAvailable(portToCheck) {
  return new Promise((resolve) => {
    const server = net.createServer()
    server.once('error', () => resolve(false))
    server.once('listening', () => {
      server.close(() => resolve(true))
    })
    server.listen(portToCheck, host)
  })
}

function stopServer() {
  if (stopping || vite.exitCode !== null) {
    return Promise.resolve()
  }
  stopping = true

  if (process.platform === 'win32') {
    return new Promise((resolve) => {
      const killer = spawn('taskkill', ['/pid', String(vite.pid), '/T', '/F'], {
        stdio: 'ignore',
      })
      killer.on('exit', () => resolve())
      killer.on('error', () => resolve())
    })
  }

  vite.kill('SIGTERM')
  return Promise.race([
    new Promise((resolve) => vite.on('exit', () => resolve())),
    delay(1000).then(() => {
      vite.kill('SIGKILL')
    }),
  ])
}

function delay(ms) {
  return new Promise((resolve) => {
    setTimeout(resolve, ms)
  })
}
