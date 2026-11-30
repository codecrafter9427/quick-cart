import type { Config } from "tailwindcss";

export default {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "var(--ink)",
        muted: "var(--muted)",
        accent: "var(--accent)",
        lime: "var(--lime)",
        surface: "var(--surface)",
        danger: "var(--danger)",
        warn: "var(--warn)",
        ok: "var(--ok)",
      },
      fontFamily: {
        sans: ["var(--font-body)", "Segoe UI", "Helvetica Neue", "sans-serif"],
        mono: ["var(--font-mono)", "Cascadia Mono", "Consolas", "monospace"],
      },
      boxShadow: {
        panel: "var(--shadow-sm)",
        raised: "var(--shadow-md)",
      },
    },
  },
  plugins: [],
} satisfies Config;