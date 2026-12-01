// The web app manifest and the worker's precache rule, in one place so unit tests can check them
// (pwa.spec.ts) and vite.config.ts uses the same objects.
// Colours are the Card Mobile tokens (tokens.css): the app bar is --card-surface, the page is
// --card-canvas. The manifest is static, so it carries the default language, Arabic right to left;
// the page itself sets English left to right at run time (main.ts).
const icons = '/assets/card/frontend/icons/'

export const precachePatterns = ['**/*.{js,css,woff2,png}']

export const webManifest = {
  name: 'Card',
  short_name: 'Card',
  id: '/cdms/',
  start_url: '/cdms/',
  scope: '/cdms/',
  display: 'standalone' as const,
  orientation: 'any' as const,
  lang: 'ar',
  dir: 'rtl' as const,
  background_color: '#f8f8f8',
  theme_color: '#ffffff',
  icons: [
    { src: `${icons}icon-144.png`, sizes: '144x144', type: 'image/png' },
    { src: `${icons}icon-192.png`, sizes: '192x192', type: 'image/png' },
    { src: `${icons}icon-256.png`, sizes: '256x256', type: 'image/png' },
    { src: `${icons}icon-384.png`, sizes: '384x384', type: 'image/png' },
    { src: `${icons}icon-512.png`, sizes: '512x512', type: 'image/png' },
    {
      src: `${icons}icon-maskable-512.png`,
      sizes: '512x512',
      type: 'image/png',
      purpose: 'maskable',
    },
  ] as { src: string; sizes: string; type: string; purpose?: string }[],
}
