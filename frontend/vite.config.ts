/// <reference types="vitest/config" />
import { defineConfig, type ViteDevServer } from 'vite';
import react from '@vitejs/plugin-react';
import fs from 'fs';
import path from 'path';

const apiTarget = process.env.VITE_API_URL || 'http://localhost:8000';
const hmrPort = Number(process.env.VITE_HMR_PORT) || 5173;
const hmrHost = process.env.VITE_HMR_HOST || 'localhost';

/**
 * Vite plugin that watches the src directory using Node's fs.watchFile polling.
 *
 * Docker Desktop on Windows does not propagate host filesystem events into the
 * Linux container's inotify, and Vite's bundled chokidar watcher is unreliable
 * inside bind-mounted directories. This plugin walks src, polls each file with
 * fs.watchFile, and pushes HMR updates (or full reloads for new files) over
 * Vite's WebSocket.
 */
function dockerWatchSrcPlugin() {
  return {
    name: 'docker-watch-src',
    configureServer(server: ViteDevServer) {
      const srcPath = `${server.config.root}/src`;
      const watchedFiles = new Map<string, fs.StatsListener>();

      const notifyChange = (file: string) => {
        const modules = server.moduleGraph.getModulesByFile(file);
        if (modules && modules.size > 0) {
          for (const moduleNode of modules) {
            server.moduleGraph.invalidateModule(moduleNode);
          }
          const [moduleNode] = modules;
          server.ws.send({
            type: 'update',
            updates: [
              {
                type: file.endsWith('.css') ? 'css-update' : 'js-update',
                path: moduleNode.url,
                acceptedPath: moduleNode.url,
                timestamp: Date.now(),
              },
            ],
          });
        } else {
          server.ws.send({ type: 'full-reload', path: file });
        }
      };

      const watchFile = (file: string) => {
        if (watchedFiles.has(file)) return;
        const listener: fs.StatsListener = (curr, prev) => {
          if (curr.mtime.getTime() !== prev.mtime.getTime()) {
            notifyChange(file);
          }
        };
        fs.watchFile(file, { interval: 300 }, listener);
        watchedFiles.set(file, listener);
      };

      const unwatchFile = (file: string) => {
        const listener = watchedFiles.get(file);
        if (listener) {
          fs.unwatchFile(file, listener);
          watchedFiles.delete(file);
        }
      };

      const scan = () => {
        if (!fs.existsSync(srcPath)) return;
        const newFiles = new Set<string>();
        const walk = (dir: string) => {
          for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
            const fullPath = path.join(dir, entry.name);
            if (entry.isDirectory()) {
              if (entry.name !== 'node_modules' && entry.name !== '.git') {
                walk(fullPath);
              }
            } else if (/\.(tsx?|jsx?|css|json)$/.test(entry.name)) {
              newFiles.add(fullPath);
            }
          }
        };
        walk(srcPath);

        for (const file of newFiles) {
          if (!watchedFiles.has(file)) {
            watchFile(file);
          }
        }
        for (const file of watchedFiles.keys()) {
          if (!newFiles.has(file)) {
            unwatchFile(file);
          }
        }
      };

      scan();
      const scanInterval = setInterval(scan, 2000);

      server.config.logger.info(`[docker-watch-src] watching ${watchedFiles.size} files in ${srcPath}`);

      server.httpServer?.on('close', () => {
        clearInterval(scanInterval);
        for (const file of watchedFiles.keys()) {
          unwatchFile(file);
        }
      });
    },
  };
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), dockerWatchSrcPlugin()],
  server: {
    port: 5173,
    host: '0.0.0.0',
    strictPort: true,
    proxy: {
      '/conversations': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/providers': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/languages': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/health': {
        target: apiTarget,
        changeOrigin: true,
      },
      '/speech': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
    hmr: {
      host: hmrHost,
      port: hmrPort,
    },
    watch: null,
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    css: false,
  },
});
