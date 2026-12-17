/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      colors: {
        sidebar: "#111319",
        sidebarActive: "#1C2130",
        canvas: "#F7F8FA",
        brand: {
          50: "#EEF2FF",
          100: "#E0E7FF",
          500: "#3B5BFF",
          600: "#2E5BFF",
          700: "#2246D8",
        },
      },
    },
  },
  plugins: [],
};
