/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        clinical: {
          navy: "#0F172A",
          slate: "#1E293B",
          teal: "#0F766E",
          "teal-soft": "#CCFBF1",
          surface: "#F8FAFC",
          border: "#E2E8F0",
          danger: "#B91C1C",
          "danger-soft": "#FEF2F2",
          amber: "#B45309",
          "amber-soft": "#FFFBEB",
        },
      },
      fontFamily: {
        sans: ["Inter", "Inter Fallback", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
