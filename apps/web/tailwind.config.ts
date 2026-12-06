import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#1c1917",
        paper: "#faf7f2",
        accent: "#b45309",
        line: "#e7e0d5",
        muted: "#78716c",
      },
      fontFamily: {
        serif: ["ui-serif", "Georgia", "Songti SC", "serif"],
        sans: ["ui-sans-serif", "system-ui", "PingFang SC", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
