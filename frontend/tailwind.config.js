/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', "ui-sans-serif", "system-ui", "-apple-system", "sans-serif"],
        serif: ['"Instrument Serif"', '"Playfair Display"', "Georgia", "serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        studio: {
          bg: "#090909",
          sidebar: "#0D0D0D",
          header: "#0A0A0A",
          surface: "#121212",
          elevated: "#171717",
          input: "#191919",
          hover: "#1D1D1D",
          active: "#202020",
          border: "#292929",
          borderSubtle: "#202020",
          borderStrong: "#404040",
          text: "#F5F5F5",
          secondary: "#A3A3A3",
          muted: "#858585",
          amber: "#BBA47A",
          amberSubtle: "#D2C5AE",
        },
        brand: {
          canvas: "#090909",
          sidebar: "#0D0D0D",
          deep: "#121212",
          primary: "#F5F5F5",
          violet: "#A3A3A3",
          electric: "#D4D4D4",
          cyan: "#BBA47A",
          ink: "#F5F5F5",
        },
      },
      boxShadow: {
        glass: "0 20px 50px -18px rgba(0, 0, 0, 0.85)",
        studio:
          "0 16px 40px -18px rgba(0, 0, 0, 0.82), inset 0 1px 0 0 rgba(255, 255, 255, 0.03)",
      },
      animation: {
        "fade-in-slide": "fadeInSlide 0.22s ease-out",
      },
      keyframes: {
        fadeInSlide: {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "none" },
        },
      },
    },
  },
  plugins: [],
};
