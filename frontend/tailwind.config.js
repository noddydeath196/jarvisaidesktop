/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        cyan: { DEFAULT: '#00F0FF', bright: '#5FF7FF' },
        electric: '#0077FF',
        navy: '#030B16',
        panel: '#071625',
        ink: '#E4F7FF',
        muted: '#87A9C4',
        success: '#00FFCC',
        warning: '#FFB547',
        danger: '#FF4567',
      },
      fontFamily: {
        display: ['Orbitron', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        glow: '0 0 18px rgba(0, 240, 255, 0.25), inset 0 0 18px rgba(0, 240, 255, 0.05)',
        'glow-strong': '0 0 32px rgba(0, 240, 255, 0.4)',
      },
    },
  },
  plugins: [],
};
