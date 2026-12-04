/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#090D16",
        sidebar: "#0D121F",
        surface: {
          DEFAULT: "#131B2E",
          hover: "#1E293B",
          active: "#25334D",
        },
        border: {
          subtle: "#1E293B",
          muted: "#334155",
          accent: "#6366F1",
        },
        accent: {
          primary: "#6366F1",       // Electric Indigo
          "primary-hover": "#4F46E5",
          secondary: "#38BDF8",     // Sky Cyan
        },
        content: {
          primary: "#F8FAFC",
          secondary: "#94A3B8",
          muted: "#64748B",
        },
        status: {
          success: "#10B981",
          warning: "#F59E0B",
          error: "#EF4444",
          info: "#3B82F6",
        },
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "ui-monospace", "monospace"],
      },
      borderRadius: {
        sm: "4px",
        DEFAULT: "6px",
        md: "6px",
        lg: "8px",
        xl: "12px",
      },
      boxShadow: {
        card: "0 1px 3px rgba(0,0,0,0.5), 0 1px 2px rgba(0,0,0,0.4)",
        dropdown: "0 10px 15px -3px rgba(0,0,0,0.6), 0 4px 6px -4px rgba(0,0,0,0.5)",
        glow: "0 0 20px rgba(99, 102, 241, 0.2)",
      },
    },
  },
  plugins: [],
};
