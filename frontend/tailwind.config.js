/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#070b16',
          900: '#0a0f1e',
          850: '#0b1222',
          800: '#0d1526',
          750: '#0f182d',
          700: '#111c35',
          600: '#162040',
          500: '#1e2b54',
        },
        cyber: {
          400: '#00d4ff',
          500: '#00b8e6',
          600: '#0099cc',
          700: '#007a99',
        },
        slate: {
          700: '#1e2a3a',
          800: '#162032',
          900: '#0d1726',
        }
      }
    },
  },
  plugins: [],
}
