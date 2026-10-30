// WatchFace.qml — Ultra-compact watch profile UI (240x240)
// Designed for smartwatch circular or square displays

import QtQuick 2.15

Item {
    id: root
    width: 240
    height: 240

    required property var theme

    Rectangle {
        anchors.fill: parent
        radius: 120
        color: "#050507"
        border.color: theme.accentPrimary
        border.width: 1

        Column {
            anchors.centerIn: parent
            spacing: 4

            Text {
                id: timeText
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDateTime(new Date(), "hh:mm")
                font.pixelSize: 48
                font.bold: true
                color: theme.textPrimary
                font.family: theme.fontFamilyMono
            }

            Text {
                id: secText
                anchors.horizontalCenter: parent.horizontalCenter
                text: Qt.formatDateTime(new Date(), ":ss")
                font.pixelSize: 18
                color: theme.accentPrimary
                font.family: theme.fontFamilyMono
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "👟 8,421 | 🔋 92%"
                font.pixelSize: 11
                color: theme.textSecondary
            }
        }

        Timer {
            interval: 500
            running: true
            repeat: true
            onTriggered: {
                timeText.text = Qt.formatDateTime(new Date(), "hh:mm")
                secText.text = Qt.formatDateTime(new Date(), ":ss")
            }
        }
    }
}
