---
name: Quiet Reading Companion
colors:
  surface: '#f9f9fb'
  surface-dim: '#d9dadc'
  surface-bright: '#f9f9fb'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f3f5'
  surface-container: '#edeef0'
  surface-container-high: '#e8e8ea'
  surface-container-highest: '#e2e2e4'
  on-surface: '#1a1c1d'
  on-surface-variant: '#46464a'
  inverse-surface: '#2f3132'
  inverse-on-surface: '#f0f0f2'
  outline: '#77767b'
  outline-variant: '#c7c6ca'
  surface-tint: '#5f5e60'
  primary: '#030304'
  on-primary: '#ffffff'
  primary-container: '#1d1d1f'
  on-primary-container: '#868587'
  inverse-primary: '#c8c6c8'
  secondary: '#5e5e63'
  on-secondary: '#ffffff'
  secondary-container: '#e0dfe4'
  on-secondary-container: '#626267'
  tertiary: '#010303'
  on-tertiary: '#ffffff'
  tertiary-container: '#191e1d'
  on-tertiary-container: '#818684'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#e4e2e4'
  primary-fixed-dim: '#c8c6c8'
  on-primary-fixed: '#1b1b1d'
  on-primary-fixed-variant: '#474649'
  secondary-fixed: '#e3e2e7'
  secondary-fixed-dim: '#c7c6cb'
  on-secondary-fixed: '#1a1b1f'
  on-secondary-fixed-variant: '#46464b'
  tertiary-fixed: '#dfe4e1'
  tertiary-fixed-dim: '#c2c8c5'
  on-tertiary-fixed: '#171d1b'
  on-tertiary-fixed-variant: '#424846'
  background: '#f9f9fb'
  on-background: '#1a1c1d'
  surface-variant: '#e2e2e4'
typography:
  display-title:
    fontFamily: Newsreader
    fontSize: 34px
    fontWeight: '600'
    lineHeight: '1.4'
  h1-title:
    fontFamily: Newsreader
    fontSize: 28px
    fontWeight: '600'
    lineHeight: '1.5'
  body-reading:
    fontFamily: Manrope
    fontSize: 18px
    fontWeight: '400'
    lineHeight: '1.8'
  body-ui:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.6'
  label-caps:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: '1.2'
    letterSpacing: 0.05em
  caption:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  unit: 4px
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 40px
  xxl: 64px
  container-max: 680px
  gutter: 20px
---

## Brand & Style

The design system is rooted in the philosophy of "Quiet Technology." It moves away from the attention-seeking patterns of modern apps, favoring a restrained, precise, and warm environment that honors the act of reading. The brand personality is professional and trustworthy, functioning as a silent, high-quality companion rather than a demanding tool.

The visual style is a blend of **Apple-inspired Minimalism** and **Modern Corporate** aesthetics. It utilizes a vast amount of breathing space to reduce cognitive load, ensuring that the interface feels like a native extension of the hardware. The emotional response is one of calm and intellectual focus, achieved through a "Sanctuary" aesthetic—where every pixel serves a purpose and nothing competes with the content.

## Colors

The palette is intentionally desaturated to create a "paper-like" warmth that is easy on the eyes during long reading sessions. 

- **Primary & Neutral:** We use Warm White (#FBFBFD) as the primary canvas, providing a softer contrast than pure white. Soft Grays (#F5F5F7) are used for structural division and secondary surfaces.
- **Typography:** Graphite Black (#1D1D1F) provides deep, precise legibility for body text, while Mist Gray (#86868B) is reserved for secondary information and metadata.
- **Accents:** A subtle Sage Green (#E8EDEA) acts as the sole functional accent color for highlights, progress indicators, or "active" states. This keeps the interface organic and calm. Metallic accents are suggested through the use of subtle gradients in icon sets or hairline borders.

## Typography

Typography is the core of this design system. It focuses on a clear hierarchy that distinguishes between "Reading Content" and "UI Navigation."

- **The Reading Experience:** We use **Newsreader** for headlines and titles to provide a literary, authoritative feel. For the primary reading experience, a generous **1.8 line-height** is mandatory to ensure the eye flows easily across Chinese characters. 
- **The UI Framework:** **Manrope** and **Inter** provide a balanced, functional counterpoint for navigation and labels. 
- **Chinese Characters:** When rendering Chinese text, use system-native fonts (PingFang SC) with a priority on optical sizing and slightly increased tracking (letter-spacing) for titles to mirror the airy layout.

## Layout & Spacing

This design system employs a **Fixed Content Grid** within a fluid container. For the reading view, the optimal line length is constrained to a maximum width of 680px to prevent eye fatigue.

- **Purposeful Whitespace:** Margin and padding should be "uncomfortably large" compared to standard utility apps. Use the `xl` (40px) and `xxl` (64px) units to separate major content blocks.
- **Rhythm:** An 8pt grid system governs all components, but the "breathing space" philosophy takes precedence over density. Elements are never crowded; if a screen feels busy, increase the padding-bottom of the preceding element.

## Elevation & Depth

Depth is conveyed through **Tonal Layering** and **Faint Glassmorphism** rather than traditional shadows.

- **Surfaces:** Use a two-tier system. Tier 1 (Background) is #FBFBFD. Tier 2 (Cards/Floating Elements) is #FFFFFF with a 1px border of #F5F5F7.
- **Shadows:** When elevation is required (e.g., a floating action menu), use a "Mist Shadow": `0px 10px 30px rgba(0, 0, 0, 0.03)`. It should be barely perceptible, suggesting a soft lift.
- **Glassmorphism:** Navigation bars and tool overlays use a high-density background blur (20px to 30px) with 80% opacity of the background color. This maintains the "Native OS" feel without the flashiness of modern web trends.

## Shapes

The shape language is sophisticated and soft. Following the "Apple-inspired" aesthetic, we use **continuous curvature** (squircle-like) rather than simple geometric radii.

- **Main Cards:** 20px radius.
- **Secondary Elements (Buttons/Inputs):** 12px radius.
- **Selection Indicators:** Use 8px radius or pill shapes for high-contrast labels.
- **Borders:** All borders should be "Hairline" width (0.5pt to 1pt) and colored in #F5F5F7 or a slightly darker gray if on a tinted background.

## Components

- **Buttons:** Primary buttons use Graphite Black (#1D1D1F) with white text. Secondary buttons use a Sage Green tint (#E8EDEA) with black text. Interaction states should be a subtle opacity shift (from 100% to 90%).
- **Reading Cards:** These are the centerpiece. Use a 20px radius, no border, and a "Mist Shadow." Typography inside cards should have the 1.8 line-height applied strictly.
- **Input Fields:** Minimalist design—only a bottom hairline border that thickens slightly on focus, or a light gray (#F5F5F7) flood-fill with a 12px radius and no border.
- **Selection Chips:** Small, pill-shaped elements using the Sage Green (#E8EDEA) for the active state and the Soft Gray (#F5F5F7) for inactive states.
- **Progress Bars:** Thin, 4px height bars. The track is #F5F5F7 and the filler is Sage Green (#E8EDEA) or Graphite Black (#1D1D1F) for high-importance metrics.
- **Navigation:** Bottom tab bars should use the frosted glass (Backdrop Blur) effect to allow the content colors to bleed through subtly as the user scrolls.