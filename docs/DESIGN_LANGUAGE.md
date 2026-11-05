# KAIN_OS Obsidian Design Language Specification (v3)

## 1. Design Philosophy
Obsidian is an uncompromising, true-black-first design system engineered for high-refresh OLED and micro-LED displays. It merges the surgical precision of modern desktop workflows with the fluid, tactile feedback of modern mobile interfaces.

### Core Principles
1. **True OLED Black (`#000000`) Base**: Emits 0 nits of light on OLED pixels, maximizes contrast ratio to infinity, and reduces display power consumption by up to 34%.
2. **Nova Radiant Hierarchy (`#7C5CFF`)**: Uses a single high-frequency violet/indigo wavelength as the primary interactive beacon, guiding the user's eye without cognitive fatigue.
3. **The Pulse Pill**: An interactive, dynamic status capsule anchored to the hardware display notch or top bezel that gracefully expands and contracts based on system events and background tasks.
4. **Physically-Modeled Spring Motion**: No arbitrary cubic bezier curves. Every transition is governed by damped harmonic oscillator equations with mass, stiffness, and damping.
5. **Universal Adaptive Scaling**: One design language and component library spanning 360x360 round smartwatches to 7680x4320 8K workstations and TVs.

---

## 2. Color Palette & Surface Tokens

### 2.1 Surfaces (Dark Mode / Default)
| Token | Hex Value | RGB | Usage |
| :--- | :--- | :--- | :--- |
| `surface.base` | `#000000` | `rgb(0, 0, 0)` | Root desktop, wallpaper background, lockscreen |
| `surface.level0` | `#0A0A0C` | `rgb(10, 10, 12)` | Navigation bars, window sidebars, status bars |
| `surface.level1` | `#121216` | `rgb(18, 18, 22)` | Standard cards, lists, table rows |
| `surface.level2` | `#1A1A20` | `rgb(26, 26, 32)` | Hover states, active items, secondary modals |
| `surface.level3` | `#22222A` | `rgb(34, 34, 42)` | Elevated dropdowns, context menus, tooltips |

### 2.2 Borders & Dividers
| Token | Hex Value | RGB | Usage |
| :--- | :--- | :--- | :--- |
| `border.subtle` | `#262630` | `rgb(38, 38, 48)` | Card outlines, row dividers, panel boundaries |
| `border.interactive`| `#363644` | `rgb(54, 54, 68)` | Button outlines, input field borders |
| `border.active` | `#7C5CFF` | `rgb(124, 92, 255)`| Keyboard focus rings, selected cards |

### 2.3 Accents & Semantic Signals
| Token | Hex Value | RGB | Usage |
| :--- | :--- | :--- | :--- |
| `accent.primary` | `#7C5CFF` | `rgb(124, 92, 255)`| Nova primary accent, primary action buttons |
| `accent.secondary`| `#9B82FF` | `rgb(155, 130, 255)`| Nova secondary, progress gradients |
| `accent.cyan` | `#00D2FF` | `rgb(0, 210, 255)` | Informational badges, web links |
| `signal.success` | `#34C759` | `rgb(52, 199, 89)` | Verified boot badge, operational status |
| `signal.warning` | `#FF9F0A` | `rgb(255, 159, 10)`| Low battery, elevated permission prompt |
| `signal.danger` | `#FF453A` | `rgb(255, 69, 58)` | Destructive action, failed security check |

### 2.4 Typography & Text Colors
| Token | Hex Value | Contrast Ratio (vs #000000) |
| :--- | :--- | :--- |
| `text.primary` | `#F2F2F5` | 18.6:1 (AAA Pass) |
| `text.secondary` | `#9A9AA5` | 9.4:1 (AAA Pass) |
| `text.muted` | `#5A5A68` | 4.6:1 (AA Pass) |
| `text.accent` | `#7C5CFF` | 5.8:1 (AA Pass) |

---

## 3. Geometry & Spatial Grid

- **Base Unit**: 8-point spatial grid (`8px`, `16px`, `24px`, `32px`, `48px`, `64px`).
- **Corner Radii (Squircle Superellipse)**:
  - `radius.sm` (`8px`): Badges, tooltips, small input fields.
  - `radius.md` (`16px`): Standard cards, dialog buttons, media covers.
  - `radius.lg` (`24px`): Modals, sheets, floating dock bar.
  - `radius.pill` (`9999px` / full): The Pulse Pill, tag chips, capsule buttons.

---

## 4. The Pulse Pill Specification

The **Pulse Pill** is the persistent sensory anchor of KAIN_OS. Located top-center:
- **Default State**: Width 280-360px, Height 34-40px. Displays real-time OS status (`⚡ KAIN_OS Ready  •  Wi-Fi 6  •  98%`).
- **Expanded Media State**: Expands smoothly via spring physics to Width 420px, Height 64px displaying album thumbnail, track name, and scrubber.
- **Alert / Call State**: Width 480px, Height 72px with interactive buttons ("Answer", "Decline", or "Authorize").
- **Haptic/Glow Boundary**: 1px border in `#3C325A` with subtle Nova `#7C5CFF` radiant glow.

---

## 5. Physically Modeled Spring Physics

All motion in KAIN_OS is driven by the damped harmonic oscillator differential equation:
\[ m \cdot \ddot{x} + c \cdot \dot{x} + k \cdot x = 0 \]

Standard spring profiles:
1. **Snappy Spring (`520/38`)**:
   - Stiffness: $520\text{ N/m}$, Damping: $38\text{ Ns/m}$, Mass: $1.0\text{ kg}$.
   - Damping Ratio: $\zeta \approx 0.83$ (critically near deadbeat, zero overshoot).
   - Settle Time: $< 140\text{ ms}$. Used for button presses, toggles, checkbox clicks.
2. **Smooth Spring (`300/30`)**:
   - Stiffness: $300\text{ N/m}$, Damping: $30\text{ Ns/m}$, Mass: $1.0\text{ kg}$.
   - Damping Ratio: $\zeta \approx 0.866$.
   - Settle Time: $< 280\text{ ms}$. Used for sheet presentation, window docking, navigation stacks.
3. **Gentle Spring (`180/26`)**:
   - Stiffness: $180\text{ N/m}$, Damping: $26\text{ Ns/m}$, Mass: $1.0\text{ kg}$.
   - Damping Ratio: $\zeta \approx 0.968$.
   - Settle Time: $< 380\text{ ms}$. Used for Pulse Pill expansion and wallpaper transitions.

---

## 6. Form Factor Adaptations

| Form Factor | Screen Resolution | Layout Archetype | Primary Input | Frame Target |
| :--- | :--- | :--- | :--- | :--- |
| **Smartwatch** | 360x360 (Round) | Radial gauges, glanceable tiles | Rotary crown + Tap | 60 Hz |
| **Phone** | 1080x2400 (20:9) | Single-column fluid stack | Touch gestures (swipe, edge flick) | 120 Hz |
| **Tablet** | 1600x2560 (16:10) | Dual-pane sidebar + spatial canvas | Touch + Stylus with palm rejection | 120 Hz |
| **Laptop** | 1920x1080 (16:9) | Multi-window tiling + status pill | 4-finger trackpad gestures | 60/120 Hz |
| **Desktop** | 2560x1440+ (16:9) | Freeform multi-monitor tiling | Mouse + Keyboard shortcuts | 144+ Hz |
| **Television** | 3840x2160 (16:9) | 10-foot leanback D-pad cards | Remote control D-pad + Voice | 60 Hz |
