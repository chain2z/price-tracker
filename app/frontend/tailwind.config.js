/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#18212f",
        muted: "#64748b",
        line: "#d9e2ec",
        lotus: "#0f9f6e",
        watsons: "#00a0b0",
        bigc: "#d71920",
        tops: "#ef4444",
        konvy: "#7c3aed"
      },
      boxShadow: {
        panel: "0 12px 36px rgba(15, 23, 42, 0.08)"
      }
    }
  },
  plugins: []
};
