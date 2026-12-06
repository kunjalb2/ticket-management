/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        status: {
          open: "#2563eb",
          in_progress: "#4f46e5",
          on_hold: "#d97706",
          pending_approval: "#7c3aed",
          done: "#16a34a",
          rejected: "#dc2626",
        },
        priority: {
          critical: "#dc2626",
          high: "#ea580c",
          medium: "#d97706",
          low: "#64748b",
        },
      },
    },
  },
  plugins: [],
};
