// KainCard.qml — KAIN_OS Card / Surface Component
// Glassmorphism card with blur, border, shadow, press interaction
// Used for: app icons, widgets, notification tiles, settings cards

import QtQuick 2.15
import QtQuick.Effects

Item {
    id: root

    // ── API ───────────────────────────────────────────────────────────────────
    required property var theme

    property bool interactive: false    // enables press animation
    property bool glass:       false    // glassmorphism style
    property real elevation:   1        // 0-3: shadow intensity
    property color fillColor:  theme.surfacePrimary

    signal clicked()
    signal pressAndHold()

    // ── Press state ───────────────────────────────────────────────────────────
    property bool _pressed: hoverHandler.pressed

    // ── Shadow ────────────────────────────────────────────────────────────────
    layer.enabled: elevation > 0
    layer.effect: MultiEffect {
        shadowEnabled: true
        shadowColor: theme.shadowColor
        shadowVerticalOffset: elevation * 3
        shadowHorizontalOffset: 0
        shadowBlur: elevation * 0.4
        blurEnabled: root.glass
        blur: root.glass ? 0.5 : 0
    }

    // ── Background ────────────────────────────────────────────────────────────
    Rectangle {
        id: bg
        anchors.fill: parent
        radius: theme.radiusLg
        color: root.glass ? theme.glassPrimary : root.fillColor
        border.color: theme.borderPrimary
        border.width: 0.5

        // Press scale animation
        scale: root.interactive && root._pressed ? 0.97 : 1.0
        Behavior on scale {
            SpringAnimation { spring: 7; damping: 0.75; mass: 0.4 }
        }

        // Hover highlight
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: root._pressed  ? Qt.rgba(0, 0, 0, 0.06)
                 : hoverHandler.containsMouse ? Qt.rgba(1, 1, 1, 0.04)
                 : "transparent"
            Behavior on color { ColorAnimation { duration: 80 } }
        }
    }

    // ── Input handling ────────────────────────────────────────────────────────
    HoverHandler { id: hoverHandler }

    TapHandler {
        enabled: root.interactive
        onTapped: root.clicked()
        onLongPressed: root.pressAndHold()
    }
}
