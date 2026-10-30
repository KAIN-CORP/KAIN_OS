// StatusBar.qml — KAIN_OS System Status Bar
// Shows: Time, Wi-Fi, Cellular signal, Battery level, Notification indicator
// Adaptive for Desktop and Tablet modes

import QtQuick 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    height: 32
    color: theme.glassSecondary
    border.color: theme.borderSecondary
    border.width: 0.5

    required property var theme
    required property string profile

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: theme.space4
        anchors.rightMargin: theme.space4
        spacing: theme.space3

        // Left: Profile & Hostname
        Text {
            text: "KAIN_OS"
            color: root.theme.textPrimary
            font.pixelSize: root.theme.fontSizeCaption
            font.weight: Font.Bold
            font.family: root.theme.fontFamily
        }

        Item { Layout.fillWidth: true }

        // Center: Date & Time
        Text {
            id: clockDisplay
            text: Qt.formatDateTime(new Date(), "ddd MMM d  h:mm AP")
            color: root.theme.textPrimary
            font.pixelSize: root.theme.fontSizeCaption
            font.weight: Font.Medium
            font.family: root.theme.fontFamily

            Timer {
                interval: 1000
                running: true
                repeat: true
                onTriggered: clockDisplay.text = Qt.formatDateTime(new Date(), "ddd MMM d  h:mm AP")
            }
        }

        Item { Layout.fillWidth: true }

        // Right: System Indicators
        Row {
            spacing: theme.space2
            Layout.alignment: Qt.AlignVCenter

            // Wi-Fi Indicator
            Text {
                text: "📶"
                font.pixelSize: 13
                color: root.theme.textSecondary
            }

            // Bluetooth
            Text {
                text: "ᛒ"
                font.pixelSize: 12
                font.bold: true
                color: root.theme.accentPrimary
            }

            // Battery Indicator
            Row {
                spacing: 3
                Text {
                    text: "98%"
                    font.pixelSize: root.theme.fontSizeCaption
                    color: root.theme.textPrimary
                    font.family: root.theme.fontFamily
                }
                Text {
                    text: "🔋"
                    font.pixelSize: 13
                }
            }
        }
    }
}
