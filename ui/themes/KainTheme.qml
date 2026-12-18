// KainTheme.qml — Design token system for KAIN_OS (Obsidian Neon Dark & Nordic Slate Light)
// Synced with ui/themes/tokens.json v3.1.0.

pragma Singleton

import QtQuick 2.15

QtObject {
    id: theme

    // ── Mode ──────────────────────────────────────────────────────────────────
    property bool isDark: true
    property bool isTouchProfile: false

    // ── Accent colors (>= 4.5:1 WCAG AA text contrast) ───────────────────────
    property color accentCyan:       isDark ? "#00F0FF" : "#0369A1"
    property color accentPrimary:    isDark ? "#00F0FF" : "#0284C7"
    property color accentSecondary:  isDark ? "#A855F7" : "#7C3AED"
    property color accentViolet:     isDark ? "#A855F7" : "#7C3AED"
    property color accentVioletText: isDark ? "#C084FC" : "#6D28D9"
    property color accentPink:       isDark ? "#EC4899" : "#BE185D"
    property color accentSuccess:    isDark ? "#34D399" : "#065F46"
    property color accentWarning:    isDark ? "#FBBF24" : "#92400E"
    property color accentError:      isDark ? "#FB7185" : "#BE123C"

    // ── Background / Surface colors ───────────────────────────────────────────
    property color bgBoot:              "#000000"
    property color backgroundPrimary:   isDark ? "#070A12" : "#F4F6FB"
    property color backgroundSecondary: isDark ? "#0E1424" : "#FFFFFF"
    property color backgroundTertiary:  isDark ? "#131B2E" : "#EDF1F8"
    property color backgroundElevated:  isDark ? "#1A243D" : "#E2E8F4"
    property color backgroundOverlay:   isDark ? Qt.rgba(0.02, 0.03, 0.07, 0.88) : Qt.rgba(0.95, 0.96, 0.98, 0.92)

    property color surfacePrimary:   isDark ? "#131B2E" : "#EDF1F8"
    property color surfaceSecondary: isDark ? "#1A243D" : "#E2E8F4"

    // ── Text colors (all >= 4.5:1 on surface/elevated) ───────────────────────
    property color textPrimary:   isDark ? "#F5F3FF" : "#0F172A"
    property color textSecondary: isDark ? "#C4C9DB" : "#334155"
    property color textTertiary:  isDark ? "#9AA5BE" : "#475569"
    property color textMuted:     isDark ? "#9AA5BE" : "#475569"
    property color textInverse:   isDark ? "#0F172A" : "#F5F3FF"
    property color textOnAccent:  isDark ? "#070A12" : "#FFFFFF"

    // ── Border / separator ────────────────────────────────────────────────────
    property color borderPrimary:   isDark ? "#243356" : "#CBD5E1"
    property color borderSecondary: isDark ? "#334775" : "#94A3B8"

    // ── Typography (minimum 12px) ─────────────────────────────────────────────
    property string fontFamily:      "Inter, system-ui, -apple-system, sans-serif"
    property string fontFamilyMono:  "JetBrains Mono, monospace"

    property int fontSizeDisplay:  32
    property int fontSizeH1:       22
    property int fontSizeH2:       16
    property int fontSizeH3:       16
    property int fontSizeBody:     14
    property int fontSizeLabel:    13
    property int fontSizeBodySm:   13
    property int fontSizeCaption:  12

    property int fontWeightLight:   300
    property int fontWeightRegular: 400
    property int fontWeightMedium:  500
    property int fontWeightSemi:    600
    property int fontWeightBold:    700

    // ── Spacing scale (4/8 pt: 4, 8, 12, 16, 20, 24, 32, 48) ──────────────────
    property int space1:  4
    property int space2:  8
    property int space3:  12
    property int space4:  16
    property int space5:  20
    property int space6:  24
    property int space8:  32
    property int space12: 48

    // ── Touch target minimum ──────────────────────────────────────────────────
    property int touchTargetMin: isTouchProfile ? 44 : 32

    // ── Border radius (6, 10, 14, 999) ────────────────────────────────────────
    property int radiusSm:   6
    property int radiusMd:   10
    property int radiusLg:   14
    property int radiusFull: 999

    // ── Shadows ───────────────────────────────────────────────────────────────
    property color shadowColor: isDark ? Qt.rgba(0, 0, 0, 0.5)
                                       : Qt.rgba(0.06, 0.09, 0.16, 0.12)

    // ── Animation durations ───────────────────────────────────────────────────
    property int animFast:   120
    property int animNormal: 250
    property int animSlow:   400
    property int animSpring: 500

    function toggleDarkMode() {
        isDark = !isDark
    }

    function setAccentColor(color) {
        accentPrimary = color
    }
}
