import { execFileSync } from 'node:child_process'
import { readdirSync, rmSync } from 'node:fs'
import path from 'node:path'
import { defineConfig } from 'vite'

const web = import.meta.dirname
const contentDirs = ['data', 'history'].map(name => path.resolve(web, '..', name))
const sourceFiles = ['map.html', 'history.js', 'history.css', 'style.css', 'build.py'].map(name => path.join(web, name))

function redirectDirectoryPages(server, root) {
  const routes = new Map()
  for (const file of readdirSync(root, { recursive: true })) {
    if (!file.endsWith('/index.html')) continue
    const route = '/' + path.dirname(file)
    routes.set(route, route.split('/').map(encodeURIComponent).join('/') + '/')
  }
  server.middlewares.use((req, res, next) => {
    if (req.method !== 'GET' && req.method !== 'HEAD') return next()
    const [pathname, query] = req.url.split(/\?(.*)/s)
    let redirect
    try {
      redirect = routes.get(decodeURI(pathname))
    } catch {
      return next()
    }
    if (!redirect) return next()
    res.writeHead(308, { Location: redirect + (query === undefined ? '' : '?' + query) })
    res.end()
  })
}

export default defineConfig(({ command, isPreview }) => {
  const generated = path.join(web, '.generated', command)
  const pages = path.join(generated, 'pages')
  if (!isPreview) {
    // Drop obsolete pages and media from the previous generation.
    rmSync(generated, { recursive: true, force: true })
    execFileSync('python3', ['build.py'], { cwd: web, stdio: 'inherit', env: { ...process.env, GUIDE_VITE_COMMAND: command } })
  }
  return {
    root: pages,
    publicDir: path.join(generated, 'public'),
    appType: 'mpa',
    base: './',
    build: {
      outDir: path.join(web, 'dist'),
      emptyOutDir: true,
      rolldownOptions: {
        input: isPreview ? [] : readdirSync(pages, { recursive: true }).filter(name => name.endsWith('.html')).map(name => path.join(pages, name)),
      },
    },
    plugins: [{
      name: 'guangzhou-content',
      configurePreviewServer(server) {
        redirectDirectoryPages(server, path.join(web, 'dist'))
      },
      configureServer(server) {
        redirectDirectoryPages(server, pages)
        server.watcher.add([...contentDirs, ...sourceFiles])
        let timer
        server.watcher.on('all', (event, file) => {
          if (!sourceFiles.includes(file) && !contentDirs.some(dir => file.startsWith(dir + path.sep))) return
          clearTimeout(timer)
          timer = setTimeout(() => server.restart(), 150)
        })
        server.httpServer?.once('close', () => clearTimeout(timer))
      },
    }],
  }
})
