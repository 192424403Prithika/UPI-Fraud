/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ['"Instrument Serif"', "Georgia", "serif"],
      },
      colors: {
        daylight: {
          canvas: "#F6F4EF",
          card: "#FCFBF8",
          border: "#EAE6DF",
          navy: "#1D2642",
          navyDeep: "#212A4A",
          muted: "#656D85",
          lavender: "#ABAEE8",
          lavenderSoft: "#E8E9FB",
          butter: "#F6DF87",
          butterSoft: "#FDF4D4",
        },
      },
      boxShadow: {
        daylight: "0 10px 30px -6px rgba(29, 38, 66, 0.06)",
        daylightLg: "0 18px 45px -10px rgba(29, 38, 66, 0.10)",
      },
    },
  },
  plugins: [],
};
