/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', '"Plus Jakarta Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        serif: ['"Instrument Serif"', "Georgia", "serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        studio: {
          bg: "#080808",
          sidebar: "#0C0C0C",
          surface: "#111111",
          elevated: "#171717",
          input: "#191919",
          hover: "#202020",
          border: "#292929",
          borderStrong: "#333333",
          text: "#F5F5F5",
          secondary: "#A3A3A3",
          muted: "#737373",
          amber: "#C9A66B",
        },
        brand: {
          canvas: "#080808",
          sidebar: "#0C0C0C",
          deep: "#111111",
          primary: "#F5F5F5",
          violet: "#A3A3A3",
          electric: "#D4D4D4",
          cyan: "#C9A66B",
          ink: "#F5F5F5",
        },
      },
      boxShadow: {
        glass: "0 20px 50px -18px rgba(0, 0, 0, 0.85)",
        studio: "0 16px 40px -16px rgba(0, 0, 0, 0.78), inset 0 1px 0 0 rgba(255, 255, 255, 0.04)",
        "glow-primary": "0 8px 24px -8px rgba(245, 245, 245, 0.16)",
        "glow-cyan": "0 8px 24px -8px rgba(201, 166, 107, 0.2)",
      },
      keyframes: {
        floatSlow: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-6px)" },
        },
        fadeInSlide: {
          "0%": { opacity: "0", transform: "translateY(4px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "float-slow": "floatSlow 7s ease-in-out infinite",
        "fade-in": "fadeInSlide 220ms cubic-bezier(0.22, 1, 0.36, 1) forwards",
      },
    },
  },
  plugins: [],
};
