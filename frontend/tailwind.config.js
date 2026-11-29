import preset, { content } from 'frappe-ui/tailwind'

// Every value is a CSS variable of src/tokens.css, the one place the tokens are defined.
const tone = (name) => ({
  fg: `var(--status-${name}-fg)`,
  bg: `var(--status-${name}-bg)`,
  line: `var(--status-${name}-line)`,
})
const size = (name) => [`var(--text-${name})`, { lineHeight: `var(--leading-${name})` }]

/** @type {import('tailwindcss').Config} */
export default {
  presets: [preset],
  content: [...content, './index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        card: {
          canvas: 'var(--card-canvas)',
          surface: 'var(--card-surface)',
          section: 'var(--card-section)',
          line: 'var(--card-line)',
          ink: 'var(--card-ink)',
          muted: 'var(--card-muted)',
          accent: 'var(--card-accent)',
          'accent-strong': 'var(--card-accent-strong)',
          'on-accent': 'var(--card-on-accent)',
        },
        status: {
          ok: tone('ok'),
          warn: tone('warn'),
          bad: tone('bad'),
          off: tone('off'),
          info: tone('info'),
        },
      },
      fontSize: {
        'headline-md': size('headline-md'),
        'headline-sm': size('headline-sm'),
        'body-lg': size('body-lg'),
        'body-md': size('body-md'),
        'body-sm': size('body-sm'),
        'label-md': size('label-md'),
        metric: size('metric'),
      },
      borderRadius: {
        card: 'var(--radius-card)',
        control: 'var(--radius-control)',
      },
      minHeight: { touch: 'var(--touch-min)' },
    },
  },
}
