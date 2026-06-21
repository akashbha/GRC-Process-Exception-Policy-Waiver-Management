/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        sg: {
          red:  "#E30614",
          dark: "#1A1A2E",
          gray: "#F8F9FA",
        },
        risk: {
          critical: "#D32F2F",
          high:     "#F57C00",
          medium:   "#F9A825",
          low:      "#388E3C",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
}
