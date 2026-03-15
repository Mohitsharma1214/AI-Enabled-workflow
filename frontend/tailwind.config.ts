import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0f172a",
        surf: "#f8fafc",
        neon: "#10b981",
        ember: "#f97316",
        sky: "#0ea5e9"
      },
      boxShadow: {
        glow: "0 0 0 1px rgba(15, 23, 42, 0.08), 0 20px 35px -20px rgba(2, 132, 199, 0.45)"
      },
      keyframes: {
        riseIn: {
          "0%": { opacity: "0", transform: "translateY(14px)" },
          "100%": { opacity: "1", transform: "translateY(0)" }
        }
      },
      animation: {
        riseIn: "riseIn 560ms ease-out both"
      }
    }
  },
  plugins: []
};

export default config;
