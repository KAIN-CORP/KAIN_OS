// ClockWidget.qml — Adaptive clock widget for Phone/Tablet home screen

import QtQuick 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    width: compact ? 220 : 320
    height: compact ? 90 : 120

    required property var theme
    property bool compact: false

    Rectangle {
        anchors.fill: parent
        color: theme.glassPrimary
        radius: theme.radiusLg
        border.color: theme.borderSecondary
        border.width: 0.5

        ColumnLayout {
            anchors.centerIn: parent
            spacing: 2

            Text {
                id: widgetTime
                Layout.alignment: Qt.AlignHCenter
                text: Qt.formatDateTime(new Date(), "h:mm")
                font.pixelSize: root.compact ? 36 : 52
                font.weight: Font.Thin
                color: theme.textPrimary
                font.family: theme.fontFamily
            }

            Text {
                id: widgetDate
                Layout.alignment: Qt.AlignHCenter
                text: Qt.formatDateTime(new Date(), "dddd, MMMM d")
                font.pixelSize: root.compact ? 12 : 14
                color: theme.accentPrimary
                font.family: theme.fontFamily
            }
        }

        Timer {
            interval: 1000
            running: true
            repeat: true
            onTriggered: {
                widgetTime.text = Qt.formatDateTime(new Date(), "h:mm")
                widgetDate.text = Qt.formatDateTime(new Date(), "dddd, MMMM d")
            }
        }
    }
}
