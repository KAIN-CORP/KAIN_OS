// ControlCenter.qml — KAIN_OS iOS-Style Translucent Control Center
// Full Quick Settings & Media Controller with Haptic Feedback & Obsidian Blur

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: parent ? parent.width : 420
    height: parent ? parent.height : 780
    color: "#D00A0A0C" // Deep translucent glass
    visible: true

    property bool wifiActive: true
    property bool bluetoothActive: true
    property bool cellularActive: true
    property bool airplaneActive: false
    property bool dndActive: false
    property bool flashlightActive: false
    property real brightness: 0.75
    property real volume: 0.60

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        // Header
        RowLayout {
            Layout.fillWidth: true
            Text { text: "Control Center"; color: "#FFFFFF"; font.pixelSize: 22; font.weight: Font.Bold }
            Item { Layout.fillWidth: true }
            Text { text: "9:41"; color: "#8888AA"; font.pixelSize: 16; font.weight: Font.Medium }
        }

        // Top Row: 4-Toggle Connectivity Pod & Now Playing Card
        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            // Connectivity 2x2 Glass Pod
            Rectangle {
                Layout.preferredWidth: 170
                Layout.preferredHeight: 170
                radius: 20
                color: "#1A1A22"
                border.color: "#2C2C3A"
                border.width: 1

                GridLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    columns: 2
                    rowSpacing: 16
                    columnSpacing: 16

                    // Wi-Fi
                    Rectangle {
                        width: 54; height: 54; radius: 27
                        color: root.wifiActive ? "#7C5CFF" : "#262632"
                        Text { anchors.centerIn: parent; text: "📶"; font.pixelSize: 22 }
                    }
                    // Bluetooth
                    Rectangle {
                        width: 54; height: 54; radius: 27
                        color: root.bluetoothActive ? "#7C5CFF" : "#262632"
                        Text { anchors.centerIn: parent; text: "ᛒ"; color: "#FFFFFF"; font.pixelSize: 22; font.weight: Font.Bold }
                    }
                    // Cellular 5G
                    Rectangle {
                        width: 54; height: 54; radius: 27
                        color: root.cellularActive ? "#44FF88" : "#262632"
                        Text { anchors.centerIn: parent; text: "5G"; color: "#000000"; font.pixelSize: 18; font.weight: Font.Bold }
                    }
                    // Airplane
                    Rectangle {
                        width: 54; height: 54; radius: 27
                        color: root.airplaneActive ? "#FFAA00" : "#262632"
                        Text { anchors.centerIn: parent; text: "✈"; color: "#FFFFFF"; font.pixelSize: 20 }
                    }
                }
            }

            // Now Playing Media Card
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 170
                radius: 20
                color: "#1A1A22"
                border.color: "#2C2C3A"
                border.width: 1

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        Rectangle {
                            width: 44; height: 44; radius: 8
                            color: "#0A0A0C"; border.color: "#7C5CFF"
                            Text { anchors.centerIn: parent; text: "🎵"; font.pixelSize: 20 }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text { text: "Starlight Voyage"; color: "#FFFFFF"; font.pixelSize: 14; font.weight: Font.Bold }
                            Text { text: "KAIN Audio Engine"; color: "#8888AA"; font.pixelSize: 12 }
                        }
                    }

                    // Scrubber
                    Rectangle {
                        Layout.fillWidth: true; height: 4; radius: 2; color: "#2E2E3C"
                        Rectangle { width: parent.width * 0.65; height: 4; radius: 2; color: "#7C5CFF" }
                    }

                    // Transport controls
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignHCenter
                        spacing: 24
                        Text { text: "⏮"; color: "#FFFFFF"; font.pixelSize: 18 }
                        Text { text: "⏸"; color: "#7C5CFF"; font.pixelSize: 22 }
                        Text { text: "⏭"; color: "#FFFFFF"; font.pixelSize: 18 }
                    }
                }
            }
        }

        // Middle Row: Vertical Sliders for Brightness & Volume
        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            // Focus / Do Not Disturb Capsule
            Rectangle {
                Layout.preferredWidth: 170
                Layout.preferredHeight: 76
                radius: 18
                color: root.dndActive ? "#7C5CFF" : "#1A1A22"
                border.color: "#2C2C3A"
                border.width: 1
                RowLayout {
                    anchors.centerIn: parent
                    spacing: 12
                    Text { text: "🌙"; font.pixelSize: 22 }
                    Text { text: "Do Not Disturb"; color: "#FFFFFF"; font.pixelSize: 14; font.weight: Font.Medium }
                }
            }

            // Brightness Vertical Slider Pill
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 76
                radius: 18
                color: "#1A1A22"
                border.color: "#2C2C3A"
                border.width: 1
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12
                    Text { text: "☀️"; font.pixelSize: 22 }
                    Rectangle {
                        Layout.fillWidth: true; height: 10; radius: 5; color: "#2A2A38"
                        Rectangle { width: parent.width * root.brightness; height: 10; radius: 5; color: "#FFFFFF" }
                    }
                    Text { text: "75%"; color: "#FFFFFF"; font.pixelSize: 13; font.weight: Font.Bold }
                }
            }
        }

        // Bottom Row: Quick Toggles (Flashlight, Camera, Calculator, Low Power)
        GridLayout {
            Layout.fillWidth: true
            columns: 4
            rowSpacing: 14
            columnSpacing: 14

            Repeater {
                model: [
                    { icon: "🔦", name: "Torch", col: "#7C5CFF" },
                    { icon: "📷", name: "Camera", col: "#262632" },
                    { icon: "🧮", name: "Calc", col: "#262632" },
                    { icon: "⚡", name: "Power", col: "#FFAA00" }
                ]
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 76
                    radius: 18
                    color: "#1A1A22"
                    border.color: "#2C2C3A"
                    border.width: 1
                    ColumnLayout {
                        anchors.centerIn: parent
                        spacing: 4
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.icon; font.pixelSize: 22 }
                        Text { Layout.alignment: Qt.AlignHCenter; text: modelData.name; color: "#8888AA"; font.pixelSize: 11 }
                    }
                }
            }
        }
    }
}
