/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        surface2: 'var(--surface-2)',
        line: 'var(--line)',
        fg: 'var(--fg)',
        muted: 'var(--muted)',
        faint: 'var(--faint)',
        accent: 'var(--accent)',
        accentfg: 'var(--accent-fg)',
        good: 'var(--good)',
        warn: 'var(--warn)',
        bad: 'var(--bad)',
        info: 'var(--info)',
      },
      borderRadius: { sm: 'var(--r-sm)', DEFAULT: 'var(--r-sm)', md: 'var(--r-md)', lg: 'var(--r-md)' },
      fontFamily: { sans: 'var(--font-sans)' },
      fontSize: {
        xs: ['12px', '16px'],
        sm: ['13px', '18px'],
        base: ['14px', '20px'],
        lg: ['16px', '24px'],
        xl: ['20px', '28px'],
        '2xl': ['24px', '32px'],
        '3xl': ['32px', '40px'],
      },
      boxShadow: { e1: 'var(--e1)', e2: 'var(--e2)', e3: 'var(--e3)' },
      transitionDuration: { DEFAULT: '180ms' },
    },
  },
  plugins: [],
}
