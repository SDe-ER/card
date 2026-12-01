/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import { VitePWA } from 'vite-plugin-pwa'
import { precachePatterns, webManifest } from './src/pwaManifest'

// As hrms/frontend/vite.config.js. `frontendRoute` is where the site serves the app: the plugin
// proxies the bench in development and builds into card/public/frontend and card/www/cdms.html.
let resolved: readonly { name: string }[] = []

export default defineConfig({
  plugins: [
    frappeui({
      frontendRoute: '/cdms',
      // explicit, so the build also works outside a bench (CI)
      buildConfig: {
        outDir: '../card/public/frontend',
        indexHtmlPath: '../card/www/cdms.html',
        baseUrl: '/assets/card/frontend/',
      },
    }),
    vue(),
    // injectManifest with public/sw.js; main.ts registers it at /cdms/sw.js (card/pwa.py).
    VitePWA({
      registerType: 'prompt',
      strategies: 'injectManifest',
      injectRegister: null,
      injectManifest: {
        globPatterns: precachePatterns,
        // Workbox resolves a relative entry against the worker URL (/cdms/sw.js), and /cdms/<anything>
        // answers with the rendered page. Entries must be the real static URLs (scripts/check-sw.mjs).
        modifyURLPrefix: { '': '/assets/card/frontend/' },
      },
      manifest: webManifest,
    }),
    {
      // VitePWA adds manifest.webmanifest to the precache list after the prefix step, as a relative url that
      // resolves to /cdms/manifest.webmanifest (the page). The app shell does not need it: drop it.
      name: 'card-precache-no-manifest',
      configResolved(config) {
        resolved = config.plugins
      },
      // after every plugin has resolved its options, before the worker is built
      buildStart() {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const api = (resolved.find((p) => p.name === 'vite-plugin-pwa') as any)?.api
        api?.extendManifestEntries((entries: { url: string }[]) =>
          entries.filter((e) => !e.url.endsWith('.webmanifest')),
        )
      },
    },
  ],
  test: {
    projects: [
      {
        extends: true,
        test: {
          name: 'unit',
          environment: 'node',
          include: ['src/**/*.spec.ts'],
          exclude: ['src/test/**'],
          // tokens.spec.ts reads tokens.css as text; vitest empties CSS files unless they are listed
          css: { include: [/tokens\.css/] },
        },
      },
      {
        // page tests: components mounted (browser build, not SSR) with the in-memory renderer of
        // src/test/renderer.ts; no DOM library
        extends: true,
        test: {
          name: 'pages',
          environment: './src/test/web-env.ts',
          include: ['src/test/**/*.spec.ts'],
        },
      },
    ],
  },
})
