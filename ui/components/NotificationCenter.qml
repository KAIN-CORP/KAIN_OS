// NotificationCenter.qml — KAIN_OS iOS-Style Grouped Notification Center
// Swipe down from top-left with time, date, grouped app stacks, and quick reply

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: parent ? parent.width : 420
    height: parent ? parent.height : 780
    color: "#D00A0A0C" // Deep translucent glass

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        // Big Lock Screen Clock
        ColumnLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 2

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "Monday, 16 November"
                color: "#A0A0C0"
                font.pixelSize: 16
                font.weight: Font.Medium
            }
            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "09:41"
                color: "#FFFFFF"
                font.pixelSize: 64
                font.weight: Font.Bold
            }
        }

        // Section Title: Notifications
        RowLayout {
            Layout.fillWidth: true
            Text { text: "Notifications"; color: "#FFFFFF"; font.pixelSize: 18; font.weight: Font.Bold }
            Item { Layout.fillWidth: true }
            Rectangle {
                width: 24; height: 24; radius: 12
                color: "#2C2C3A"
                Text { anchors.centerIn: parent; text: "×"; color: "#8888AA"; font.pixelSize: 14 }
            }
        }

        // Grouped Notification Cards Stack
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 10

            // 1. Kain Chat (Matrix E2EE)
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 78
                radius: 16
                color: "#181820"
                border.color: "#2A2A38"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12
                    Rectangle {
                        width: 38; height: 38; radius: 8; color: "#223322"
                        Text { anchors.centerIn: parent; text: "💬"; font.pixelSize: 18 }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "KAIN Chat"; color: "#FFFFFF"; font.pixelSize: 13; font.weight: Font.Bold }
                            Item { Layout.fillWidth: true }
                            Text { text: "2m ago"; color: "#666688"; font.pixelSize: 11 }
                        }
                        Text { text: "Alex: The KAIN_OS kernel patch is ready!"; color: "#AAAAAA"; font.pixelSize: 12 }
                    }
                }
            }

            // 2. Kain Mail
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 78
                radius: 16
                color: "#181820"
                border.color: "#2A2A38"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12
                    Rectangle {
                        width: 38; height: 38; radius: 8; color: "#222238"
                        Text { anchors.centerIn: parent; text: "✉️"; font.pixelSize: 18 }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "KAIN Mail"; color: "#FFFFFF"; font.pixelSize: 13; font.weight: Font.Bold }
                            Item { Layout.fillWidth: true }
                            Text { text: "14m ago"; color: "#666688"; font.pixelSize: 11 }
                        }
                        Text { text: "Security Advisory: Verified Boot Enrolled OK"; color: "#AAAAAA"; font.pixelSize: 12 }
                    }
                }
            }

            // 3. Calendar Reminder
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 78
                radius: 16
                color: "#181820"
                border.color: "#2A2A38"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12
                    Rectangle {
                        width: 38; height: 38; radius: 8; color: "#382222"
                        Text { anchors.centerIn: parent; text: "📅"; font.pixelSize: 18 }
                    }
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 2
                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "Calendar"; color: "#FFFFFF"; font.pixelSize: 13; font.weight: Font.Bold }
                            Item { Layout.fillWidth: true }
                            Text { text: "1h ago"; color: "#666688"; font.pixelSize: 11 }
                        }
                        Text { text: "Team Standup at 10:00 AM (Continuum Call)"; color: "#AAAAAA"; font.pixelSize: 12 }
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }
    }
}
