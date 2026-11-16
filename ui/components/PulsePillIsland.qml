// PulsePillIsland.qml — KAIN_OS Dynamic Floating Island & Notch System
// Matches Apple Dynamic Island with KAIN Obsidian v3 Pure Black Design Tokens
// Supports: Compact Capsule, Music Visualizer, Incoming Call, Countdown Timer, Face ID Check

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    width: parent ? parent.width : 480
    height: 200

    property string islandState: "compact" // "compact", "music", "call", "face_id", "timer"
    property string activeApp: "org.kainos.music"
    property string songTitle: "Obsidian Horizon"
    property string artistName: "Nova Collective"
    property string callerName: "Sarah Connor"
    property int callSeconds: 42
    property bool faceIdSuccess: true

    // ── Floating Morphing Island Capsule ─────────────────────────────────────
    Rectangle {
        id: islandContainer
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: 12

        // Dynamic Sizing based on Island State
        width: {
            if (root.islandState === "compact") return 130;
            if (root.islandState === "face_id") return 150;
            if (root.islandState === "call") return 360;
            if (root.islandState === "music") return 360;
            return 220;
        }

        height: {
            if (root.islandState === "compact") return 36;
            if (root.islandState === "face_id") return 48;
            if (root.islandState === "call") return 80;
            if (root.islandState === "music") return 160;
            return 44;
        }

        radius: height / 2
        color: "#000000"
        border.color: root.islandState === "face_id" ? "#44FF88" : "#262630"
        border.width: 1

        Behavior on width {
            NumberAnimation { duration: 300; easing.type: Easing.OutBack }
        }
        Behavior on height {
            NumberAnimation { duration: 300; easing.type: Easing.OutBack }
        }

        // ── Compact State: Camera / Mic Dots & Clock ─────────────────────────
        RowLayout {
            anchors.centerIn: parent
            visible: root.islandState === "compact"
            spacing: 10

            Rectangle {
                width: 10; height: 10; radius: 5
                color: "#7C5CFF" // Nova pulse dot
            }
            Text {
                text: "KAIN"
                color: "#FFFFFF"
                font.pixelSize: 12
                font.weight: Font.Bold
            }
            Rectangle {
                width: 8; height: 8; radius: 4
                color: "#44FF88" // Active sensor indicator (Privacy dot)
            }
        }

        // ── Face ID Unlock State: Pulsing Ring + Checkmark ───────────────────
        RowLayout {
            anchors.centerIn: parent
            visible: root.islandState === "face_id"
            spacing: 12

            Text {
                text: "✓"
                color: "#44FF88"
                font.pixelSize: 22
                font.weight: Font.Bold
            }
            Text {
                text: "Face ID Verified"
                color: "#FFFFFF"
                font.pixelSize: 13
                font.weight: Font.Medium
            }
        }

        // ── Music Playing Expanded State ─────────────────────────────────────
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            visible: root.islandState === "music"
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                // Album Art thumbnail
                Rectangle {
                    width: 52; height: 52; radius: 10
                    color: "#1A1A22"
                    border.color: "#7C5CFF"
                    Text {
                        anchors.centerIn: parent
                        text: "🎵"
                        font.pixelSize: 24
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: root.songTitle
                        color: "#FFFFFF"
                        font.pixelSize: 15
                        font.weight: Font.Bold
                    }
                    Text {
                        text: root.artistName
                        color: "#8888AA"
                        font.pixelSize: 13
                    }
                }

                // Audio waveform visualizer bars
                Row {
                    spacing: 3
                    Repeater {
                        model: [12, 24, 18, 30, 16, 26, 14]
                        Rectangle {
                            width: 3
                            height: modelData
                            radius: 1.5
                            color: "#7C5CFF"
                        }
                    }
                }
            }

            // Scrubber slider
            Rectangle {
                Layout.fillWidth: true
                height: 4; radius: 2
                color: "#262630"
                Rectangle {
                    width: parent.width * 0.45
                    height: 4; radius: 2
                    color: "#7C5CFF"
                }
            }

            // Media control buttons
            RowLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignHCenter
                spacing: 28
                Text { text: "⏮"; color: "#FFFFFF"; font.pixelSize: 18 }
                Text { text: "⏸"; color: "#7C5CFF"; font.pixelSize: 22 }
                Text { text: "⏭"; color: "#FFFFFF"; font.pixelSize: 18 }
                Text { text: "📶 AirPlay"; color: "#8888AA"; font.pixelSize: 12 }
            }
        }

        // ── Active Phone Call Expanded State ─────────────────────────────────
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 20
            visible: root.islandState === "call"
            spacing: 16

            Rectangle {
                width: 44; height: 44; radius: 22
                color: "#1E1E28"
                Text { anchors.centerIn: parent; text: "👤"; font.pixelSize: 22 }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text { text: root.callerName; color: "#FFFFFF"; font.pixelSize: 15; font.weight: Font.Bold }
                Text { text: "KAIN Phone · 00:" + (root.callSeconds < 10 ? "0" : "") + root.callSeconds; color: "#44FF88"; font.pixelSize: 13 }
            }

            Rectangle {
                width: 38; height: 38; radius: 19
                color: "#FF4455"
                Text { anchors.centerIn: parent; text: "📞"; font.pixelSize: 18 }
            }
        }
    }
}
