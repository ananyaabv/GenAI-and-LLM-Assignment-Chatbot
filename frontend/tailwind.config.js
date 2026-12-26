/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,jsx,ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        "deep-teal": "#123B3A",
        "warm-coral": "#FF765E",
        "warm-coral-hover": "#F0624A",
        "soft-ivory": "#F7F5EF",
        "mint": "#BDE8DF",
        "mint-soft": "#E4F5F1",
        "amber": "#F2C66D",
        "amber-soft": "#FCF0D5",
        "dark-text": "#202C2B",
        "muted-teal": "#456160",
        "ivory-border": "#E3DED2",
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['"Fraunces"', 'Georgia', 'serif'],
      },
      boxShadow: {
        "soft-card": "0 8px 30px rgba(18, 59, 58, 0.06)",
        "composer": "0 10px 32px rgba(18, 59, 58, 0.09)",
      },
    },
  },
  plugins: [],
}
