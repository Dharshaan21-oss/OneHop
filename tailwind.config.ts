import type { Config } from 'tailwindcss'
export default {
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}'],
  theme: { extend: { colors: {
    brand: { 50: '#F3F9FE', 100: '#E2F0FB', 400: '#5DADEB', 500: '#3498DB', 900: '#174A70' },
    ink: '#172B3A', muted: '#718096', line: '#E2EDF5',
    ok: '#22A06B', warn: '#F0A43A', bad: '#E05252' },
    boxShadow: { card: '0 1px 3px rgba(23,74,112,.06), 0 6px 18px rgba(23,74,112,.06)' } } },
} satisfies Config
