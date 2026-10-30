// KainButton.qml — KAIN_OS Primary Button Component
// Variants: primary, secondary, destructive, ghost
// States: normal, hover, pressed, disabled, loading
// Full animation with spring-physics press feedback

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

AbstractButton {
    id: root

    // ── API ───────────────────────────────────────────────────────────────────
    required property var theme

    property string variant: "primary"   // primary | secondary | destructive | ghost
    property string size:    "md"        // sm | md | lg
    property bool   loading: false
    property string iconName: ""

    // ── Size mapping ──────────────────────────────────────────────────────────
    readonly property int _height: ({ sm: 32, md: 44, lg: 54 })[size] ?? 44
    readonly property int _fontSize: ({ sm: 13, md: 15, lg: 17 })[size] ?? 15
    readonly property int _hPad: ({ sm: 12, md: 20, lg: 28 })[size] ?? 20
    readonly property int _radius: theme.radiusMd

    // ── Colors by variant ─────────────────────────────────────────────────────
    readonly property color _bgNormal: {
        switch (variant) {
            case "primary":     return theme.accentPrimary
            case "secondary":   return theme.surfaceSecondary
            case "destructive": return theme.accentError
            case "ghost":       return "transparent"
            default:            return theme.accentPrimary
        }
    }
    readonly property color _textColor: {
        switch (variant) {
            case "primary":
            case "destructive": return theme.textOnAccent
            case "secondary":
            case "ghost":       return theme.textPrimary
            default:            return theme.textOnAccent
        }
    }

    implicitWidth: contentRow.implicitWidth + _hPad * 2
    implicitHeight: _height

    // ── Visual ────────────────────────────────────────────────────────────────
    background: Rectangle {
        radius: root._radius
        color: root._bgNormal
        opacity: root.enabled ? 1.0 : 0.4

        // Press animation — scale + brightness
        scale: root.pressed ? 0.96 : 1.0
        Behavior on scale {
            SpringAnimation { spring: 6; damping: 0.7; mass: 0.5 }
        }

        // Hover effect
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: root.pressed  ? Qt.rgba(0, 0, 0, 0.15)
                 : root.hovered  ? Qt.rgba(0, 0, 0, 0.08)
                 : "transparent"
            Behavior on color { ColorAnimation { duration: 100 } }
        }
    }

    // ── Content ───────────────────────────────────────────────────────────────
    contentItem: RowLayout {
        id: contentRow
        spacing: 6
        anchors.centerIn: parent

        // Icon (optional)
        Loader {
            active: root.iconName !== ""
            Layout.preferredWidth: 18
            Layout.preferredHeight: 18
            sourceComponent: Text {
                text: root.iconName   // placeholder: use icon font codepoints
                color: root._textColor
                font.pixelSize: 16
            }
        }

        // Loading spinner
        Loader {
            active: root.loading
            Layout.preferredWidth: 18
            Layout.preferredHeight: 18
            sourceComponent: BusyIndicator {
                running: true
                palette.dark: root._textColor
            }
        }

        // Label
        Text {
            visible: !root.loading
            text: root.text
            color: root._textColor
            font.pixelSize: root._fontSize
            font.weight: Font.SemiBold
            font.family: root.theme.fontFamily
            verticalAlignment: Text.AlignVCenter
        }
    }

    // ── Keyboard accessibility ────────────────────────────────────────────────
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed:  clicked()

    // ── Focus ring ────────────────────────────────────────────────────────────
    Rectangle {
        anchors { fill: parent; margins: -3 }
        radius: root._radius + 3
        color: "transparent"
        border.color: theme.accentPrimary
        border.width: 2
        visible: root.activeFocus
        opacity: 0.6
    }
}
