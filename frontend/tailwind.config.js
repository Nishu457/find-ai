/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0B0F14',
        limebrand: '#D4F53C',
        navy: {
          950: '#0B0F14', // Ink Base
          900: '#0F1629', // Deep Ink/Navy surface
          800: '#0B1A5C', // Navy Depth
          700: '#162A7A', // Elevated Navy
        },
        electric: {
          400: '#6485FF',
          500: '#2F5BFF', // Royal Primary
          600: '#234AE0',
        },
        violet: {
          400: '#D4F53C', // Lime Accent
          500: '#D4F53C',
          600: '#BCE024',
        },
      },
    },
  },
  plugins: [],
}
