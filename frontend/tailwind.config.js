/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{html,js,jsx}"],
  // The app toggles a `dark` class on <html> (ThemeContext), so dark variants
  // must follow that class - the media strategy ignored the in-app toggle.
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        // Semantic tokens (values in src/index.css flip with the theme). The
        // 3001 components are written against these; before they existed the
        // classes generated no CSS at all.
        surface: "rgb(var(--surface-rgb) / <alpha-value>)",
        ink: "rgb(var(--ink-rgb) / <alpha-value>)",
        line: "rgb(var(--line-rgb) / <alpha-value>)",
        brand: "hsl(var(--brand-hue) 100% 26.5% / <alpha-value>)",
        "brand-action": "hsl(var(--brand-hue) 100% 22% / <alpha-value>)",
        "brand-text": "hsl(var(--brand-hue) 100% 26.5% / <alpha-value>)",
        // Near-white steps the 3001 components use for dark surfaces; Tailwind's
        // default gray scale starts at 50.
        gray: {
          0: "#ffffff",
          25: "#fcfcfc",
        },
        // MenteE brand (menteeai.org): monochrome charcoal. The app's brand
        // utilities are `blue-*` (primary) and `indigo-*` (secondary), so both
        // scales render charcoal — every bg-blue-600 button, text-blue-600
        // link, and indigo gradient resolves to the brand palette with no
        // per-file churn. 600 #171717 is the mentee primary (buttons, text);
        // 700 #000000 darkens on hover; light steps tint surfaces.
        // Single-knob brand accent. Every blue-* utility resolves to an HSL
        // value derived from --brand-hue, so changing that one CSS variable in
        // src/index.css re-themes the whole app (24 = burnt orange).
        blue: {
          50: 'hsl(var(--brand-hue) 80% 96% / <alpha-value>)',
          100: 'hsl(var(--brand-hue) 75% 92% / <alpha-value>)',
          200: 'hsl(var(--brand-hue) 70% 85% / <alpha-value>)',
          300: 'hsl(var(--brand-hue) 65% 72% / <alpha-value>)',
          400: 'hsl(var(--brand-hue) 80% 55% / <alpha-value>)',
          500: 'hsl(var(--brand-hue) 95% 40% / <alpha-value>)',
          600: 'hsl(var(--brand-hue) 100% 26.5% / <alpha-value>)',
          700: 'hsl(var(--brand-hue) 100% 22% / <alpha-value>)',
          800: 'hsl(var(--brand-hue) 100% 18% / <alpha-value>)',
          900: 'hsl(var(--brand-hue) 100% 14% / <alpha-value>)',
          950: 'hsl(var(--brand-hue) 100% 8% / <alpha-value>)',
        },
        indigo: {
          50: '#f7f7f7',
          100: '#e9e9e9',
          200: '#d4d4d4',
          300: '#b3b3b3',
          400: '#8a8a8a',
          500: '#6b6b6b',
          600: '#171717',
          700: '#000000',
          800: '#000000',
          900: '#171717',
          950: '#0a0a0a',
        },
        primary: {
          50: '#f7f7f7',
          100: '#e9e9e9',
          200: '#d4d4d4',
          300: '#b3b3b3',
          400: '#8a8a8a',
          500: '#6b6b6b',
          600: '#171717',
          700: '#000000',
          800: '#000000',
          900: '#171717',
        },
        secondary: {
          50: '#fafafa',
          100: '#f5f5f5',
          200: '#e5e5e5',
          300: '#d4d4d4',
          400: '#a3a3a3',
          500: '#737373',
          600: '#525252',
          700: '#404040',
          800: '#262626',
          900: '#171717',
        },
        accent: {
          50: '#f7f7f7',
          100: '#e9e9e9',
          200: '#d4d4d4',
          300: '#b3b3b3',
          400: '#8a8a8a',
          500: '#6b6b6b',
          600: '#171717',
          700: '#000000',
          800: '#000000',
          900: '#171717',
        },
        success: {
          50: '#f0fdf4',
          100: '#dcfce7',
          200: '#bbf7d0',
          300: '#86efac',
          400: '#4ade80',
          500: '#22c55e',
          600: '#16a34a',
          700: '#15803d',
          800: '#166534',
          900: '#14532d',
        }
      },
      fontFamily: {
        sans: ['Geist', 'system-ui', 'sans-serif'],
        display: ['Geist', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        // The 3001 elevation scale: quiet, neutral, no colored glow.
        s5: "0 1px 2px rgba(16, 24, 40, 0.05)",
        s10: "0 1px 3px rgba(16, 24, 40, 0.08), 0 1px 2px rgba(16, 24, 40, 0.04)",
        s15: "0 4px 12px rgba(16, 24, 40, 0.08)",
      },
      animation: {
        'fade-in': 'fadeIn 0.8s ease-in-out',
        'fade-in-up': 'fadeInUp 0.8s ease-out',
        'fade-in-down': 'fadeInDown 0.8s ease-out',
        'slide-up': 'slideUp 0.6s ease-out',
        'slide-left': 'slideLeft 0.8s ease-out',
        'slide-right': 'slideRight 0.8s ease-out',
        'float': 'float 6s ease-in-out infinite',
        'bounce-slow': 'bounceSlow 3s ease-in-out infinite',
        'pulse-glow': 'pulseGlow 2s ease-in-out infinite',
        'gradient': 'gradient 8s ease infinite',
        'shimmer': 'shimmer 2s linear infinite',
        'wiggle': 'wiggle 1s ease-in-out infinite',
        'spin-slow': 'spin 3s linear infinite',
        'ping-slow': 'ping 3s cubic-bezier(0, 0, 0.2, 1) infinite',
        'scale-in': 'scaleIn 0.5s ease-out',
        'rotate-in': 'rotateIn 0.8s ease-out',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        fadeInUp: {
          '0%': { opacity: '0', transform: 'translateY(30px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        fadeInDown: {
          '0%': { opacity: '0', transform: 'translateY(-30px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideUp: {
          '0%': { transform: 'translateY(20px)', opacity: '0' },
          '100%': { transform: 'translateY(0)', opacity: '1' },
        },
        slideLeft: {
          '0%': { transform: 'translateX(-30px)', opacity: '0' },
          '100%': { transform: 'translateX(0)', opacity: '1' },
        },
        slideRight: {
          '0%': { transform: 'translateX(30px)', opacity: '0' },
          '100%': { transform: 'translateX(0)', opacity: '1' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-20px)' },
        },
        bounceSlow: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-15px)' },
        },
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 20px rgba(23, 23, 23, 0.35)' },
          '50%': { boxShadow: '0 0 30px rgba(23, 23, 23, 0.65)' },
        },
        gradient: {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
        shimmer: {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(100%)' },
        },
        wiggle: {
          '0%, 100%': { transform: 'rotate(-3deg)' },
          '50%': { transform: 'rotate(3deg)' },
        },
        scaleIn: {
          '0%': { transform: 'scale(0.8)', opacity: '0' },
          '100%': { transform: 'scale(1)', opacity: '1' },
        },
        rotateIn: {
          '0%': { transform: 'rotate(-180deg) scale(0.8)', opacity: '0' },
          '100%': { transform: 'rotate(0deg) scale(1)', opacity: '1' },
        }
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        'gradient-conic': 'conic-gradient(from 180deg at 50% 50%, var(--tw-gradient-stops))',
        'grid-pattern': 'url("data:image/svg+xml,%3csvg width=\'60\' height=\'60\' viewBox=\'0 0 60 60\' xmlns=\'http://www.w3.org/2000/svg\'%3e%3cg fill=\'none\' fill-rule=\'evenodd\'%3e%3cg fill=\'%239C92AC\' fill-opacity=\'0.4\'%3e%3ccircle cx=\'30\' cy=\'30\' r=\'2\'/%3e%3c/g%3e%3c/g%3e%3c/svg%3e")',
      },
      backgroundSize: {
        '300%': '300%',
      }
    },
  },
  plugins: [],
}

