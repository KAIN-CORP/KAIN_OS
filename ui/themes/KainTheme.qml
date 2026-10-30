// KainTheme.qml — Design token system for KAIN_OS
// Central source of truth for colors, typography, spacing, and radii.
// Supports dark/light mode and accent color customization.

pragma Singleton

import QtQuick 2.15

QtObject {
    id: theme

    // ── Mode ──────────────────────────────────────────────────────────────────
    property bool isDark: true  // default to dark mode

    // ── Accent color (user configurable) ─────────────────────────────────────
    property color accentPrimary:   "#4A90E2"   // KAIN Blue
    property color accentSecondary: "#7B61FF"   // KAIN Violet
    property color accentSuccess:   "#34D399"   // Green
    property color accentWarning:   "#FBBF24"   // Amber
    property color accentError:     "#F87171"   // Red

    // ── Background colors ─────────────────────────────────────────────────────
    property color backgroundPrimary:   isDark ? "#0D0D0F" : "#F5F5F7"
    property color backgroundSecondary: isDark ? "#1A1A1E" : "#FFFFFF"
    property color backgroundTertiary:  isDark ? "#242428" : "#F0F0F2"
    property color backgroundElevated:  isDark ? "#2C2C30" : "#FFFFFF"
    property color backgroundOverlay:   isDark ? Qt.rgba(0,0,0,0.7) : Qt.rgba(0,0,0,0.4)

    // ── Surface / card colors ─────────────────────────────────────────────────
    property color surfacePrimary:   isDark ? "#1C1C20" : "#FFFFFF"
    property color surfaceSecondary: isDark ? "#28282D" : "#F7F7F9"

    // ── Text colors ───────────────────────────────────────────────────────────
    property color textPrimary:   isDark ? "#F0F0F2" : "#1C1C1E"
    property color textSecondary: isDark ? "#A1A1AA" : "#6B6B6F"
    property color textTertiary:  isDark ? "#52525B" : "#AEAEB2"
    property color textInverse:   isDark ? "#1C1C1E" : "#F0F0F2"
    property color textOnAccent:  "#FFFFFF"

    // ── Border / separator ────────────────────────────────────────────────────
    property color borderPrimary:   isDark ? "#3A3A3E" : "#D1D1D6"
    property color borderSecondary: isDark ? "#2A2A2E" : "#E5E5EA"

    // ── Glassmorphism (blur + transparency) ───────────────────────────────────
    property color glassPrimary:   isDark ? Qt.rgba(0.11, 0.11, 0.13, 0.85)
                                          : Qt.rgba(0.97, 0.97, 0.98, 0.85)
    property color glassSecondary: isDark ? Qt.rgba(0.15, 0.15, 0.17, 0.75)
                                          : Qt.rgba(1.0,  1.0,  1.0,  0.75)

    // ── Typography ────────────────────────────────────────────────────────────
    property string fontFamily:      "Inter, SF Pro Display, Roboto, sans-serif"
    property string fontFamilyMono:  "JetBrains Mono, SF Mono, monospace"

    property int fontSizeDisplay:  40    // Hero / large display
    property int fontSizeH1:       28
    property int fontSizeH2:       22
    property int fontSizeH3:       18
    property int fontSizeBody:     15
    property int fontSizeBodySm:   13
    property int fontSizeCaption:  11

    property int fontWeightLight:   300
    property int fontWeightRegular: 400
    property int fontWeightMedium:  500
    property int fontWeightSemi:    600
    property int fontWeightBold:    700

    // ── Spacing scale (4px base) ──────────────────────────────────────────────
    property int space1:  4
    property int space2:  8
    property int space3:  12
    property int space4:  16
    property int space5:  20
    property int space6:  24
    property int space8:  32
    property int space10: 40
    property int space12: 48
    property int space16: 64

    // ── Border radius ─────────────────────────────────────────────────────────
    property int radiusSm:   6
    property int radiusMd:   12
    property int radiusLg:   18
    property int radiusXl:   24
    property int radiusFull: 999  // pill / circle

    // ── Shadows ───────────────────────────────────────────────────────────────
    property color shadowColor: isDark ? Qt.rgba(0, 0, 0, 0.5)
                                       : Qt.rgba(0, 0, 0, 0.12)

    // ── Animation durations ───────────────────────────────────────────────────
    property int animFast:   120  // ms — micro interactions
    property int animNormal: 250  // ms — standard transitions
    property int animSlow:   400  // ms — page transitions
    property int animSpring: 500  // ms — spring-physics animations

    // ── Easing curves ─────────────────────────────────────────────────────────
    // Use these via Easing.type in NumberAnimation
    // Standard: Easing.OutCubic
    // Enter:    Easing.OutQuart
    // Spring:   Easing.OutBack (overshoot=0.5)
    // Decel:    Easing.OutExpo

    // ── Mode toggle ───────────────────────────────────────────────────────────
    function toggleDarkMode() {
        isDark = !isDark
    }

    function setAccentColor(color) {
        accentPrimary = color
    }
}
