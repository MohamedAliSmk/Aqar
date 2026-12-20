import preset, { content } from 'frappe-ui/tailwind'

// Design tokens for the /m app. frappe-ui's preset replaces Tailwind's colour,
// radius and type scales with its own (Desk-sized: text-2xl is 18px, and there
// is no rounded-lg), so the app's own scale is added here under names that
// don't collide with frappe-ui's, and frappe-ui components keep working.
/** @type {import('tailwindcss').Config} */
export default {
  presets: [preset],
  content: [...content, './index.html', './src/**/*.{vue,js,ts}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"IBM Plex Sans Arabic"', 'InterVar', 'system-ui', 'sans-serif'],
        display: ['"Alexandria Variable"', '"IBM Plex Sans Arabic"', 'system-ui', 'sans-serif'],
      },
      colors: {
        // Nile green: the brand. 700 is the main action colour.
        brand: {
          50: '#effaf5',
          100: '#d8f2e6',
          200: '#b3e4cf',
          300: '#7fcfb0',
          400: '#49b28c',
          500: '#259671',
          600: '#18795b',
          700: '#13614b',
          800: '#124e3e',
          900: '#0f4034',
          950: '#07241d',
        },
        // Warm terracotta: دوّرلي, highlights, the "new" badge.
        accent: {
          50: '#fff5ed',
          100: '#ffe8d4',
          200: '#ffcda8',
          300: '#ffa970',
          400: '#fd7c37',
          500: '#f15a12',
          600: '#d94208',
          700: '#b43009',
          800: '#8f2810',
          900: '#742410',
        },
        // Warm neutrals (sand). Text, borders and backgrounds.
        sand: {
          0: '#ffffff',
          25: '#fdfcfa',
          50: '#f8f5f0',
          100: '#f1ece3',
          200: '#e5ddd0',
          300: '#d2c7b6',
          400: '#ab9f8c',
          500: '#857a69',
          600: '#665d50',
          700: '#4b443b',
          800: '#322d27',
          900: '#1f1b17',
        },
        whatsapp: '#1faa59',
      },
      fontSize: {
        cap: ['12px', { lineHeight: '1.4' }],
        small: ['13.5px', { lineHeight: '1.5' }],
        body: ['15px', { lineHeight: '1.6' }],
        lead: ['17px', { lineHeight: '1.55' }],
        h3: ['19px', { lineHeight: '1.4', fontWeight: '600' }],
        h2: ['23px', { lineHeight: '1.35', fontWeight: '700' }],
        h1: ['28px', { lineHeight: '1.3', fontWeight: '700' }],
        hero: ['34px', { lineHeight: '1.25', fontWeight: '700' }],
      },
      borderRadius: {
        lg: '12px',
        xl: '16px',
        '2xl': '20px',
        '3xl': '28px',
      },
      boxShadow: {
        card: '0 1px 2px rgba(31,27,23,.04), 0 4px 16px -4px rgba(31,27,23,.08)',
        float: '0 8px 30px -6px rgba(31,27,23,.18), 0 2px 6px rgba(31,27,23,.06)',
        brand: '0 6px 18px -6px rgba(19,97,75,.55)',
        accent: '0 6px 18px -6px rgba(241,90,18,.55)',
      },
      keyframes: {
        'fade-up': {
          from: { opacity: '0', transform: 'translateY(6px)' },
          to: { opacity: '1', transform: 'none' },
        },
        ring: {
          '0%': { boxShadow: '0 0 0 0 rgba(241,90,18,.45)' },
          '100%': { boxShadow: '0 0 0 14px rgba(241,90,18,0)' },
        },
      },
      animation: {
        'fade-up': 'fade-up .25s ease-out both',
        ring: 'ring 1.2s ease-out infinite',
      },
    },
  },
}
