/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Inter"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        brand: {
          canvas: "#F8F6FF",
          sidebar: "#25234A",
          deep: "#27264D",
          primary: "#7775E8",
          violet: "#6555D9",
          electric: "#478BFA",
          cyan: "#65D6E8",
          ink: "#171526",
        },
      },
      boxShadow: {
        glass: "0 12px 36px -12px rgba(39, 38, 77, 0.14)",
        "glow-primary": "0 10px 28px -6px rgba(119, 117, 232, 0.45)",
        "glow-cyan": "0 8px 24px -6px rgba(101, 214, 232, 0.45)",
      },
      keyframes: {
        floatSlow: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-8px)" },
        },
      },
      animation: {
        "float-slow": "floatSlow 6s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
