/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          900: '#0b2240',
          800: '#10315c',
          700: '#17447d',
          600: '#1e579f',
        },
      },
    },
  },
  plugins: [],
}
