/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import { VitePWA } from 'vite-plugin-pwa'
import { precachePatterns, webManifest } from './src/pwaManifest'

// As hrms/frontend/vite.config.js. `frontendRoute` is where the site serves the app: the plugin
// proxies the bench in development and builds into card/public/frontend and card/www/cdms.html.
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
      injectManifest: { globPatterns: precachePatterns },
      manifest: webManifest,
    }),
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
