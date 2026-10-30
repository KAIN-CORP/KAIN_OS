// Settings App — KAIN_OS Sample Application
// Sections: Display, Sound, Network, Privacy, Security, About
// Adaptive: phone=single column, desktop=sidebar+content

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    title: "Settings"
    visible: true
    width: 480; height: 700
    color: "#0D0D0F"

    // ── Settings model ────────────────────────────────────────────────────────
    property bool darkMode:      true
    property bool notifications: true
    property bool locationAccess: false
    property bool devMode:        false
    property real displayBrightness: 0.8
    property real fontSize: 1.0
    property string wallpaper: "default"
    property int selectedSection: 0

    ListModel {
        id: sectionsModel
        ListElement { icon: "🖥️";  name: "Display" }
        ListElement { icon: "🔊";  name: "Sound" }
        ListElement { icon: "📡"; name: "Network" }
        ListElement { icon: "🔒";  name: "Privacy" }
        ListElement { icon: "🛡️";  name: "Security" }
        ListElement { icon: "⚡";  name: "Battery" }
        ListElement { icon: "📦";  name: "Apps" }
        ListElement { icon: "ℹ️";  name: "About" }
    }

    // ── Layout ────────────────────────────────────────────────────────────────
    RowLayout {
        anchors.fill: parent
        spacing: 0

        // Sidebar (sections)
        Rectangle {
            Layout.preferredWidth: root.width < 600 ? root.width : 200
            Layout.fillHeight: true
            color: "#1A1A1E"
            visible: root.selectedSection < 0 || root.width >= 600

            Column {
                anchors.fill: parent

                Text {
                    text: "Settings"
                    font.pixelSize: 22; font.weight: Font.Bold
                    color: "#F0F0F2"; padding: 20
                }

                ListView {
                    width: parent.width
                    height: parent.height - 60
                    model: sectionsModel

                    delegate: Rectangle {
                        width: ListView.view.width; height: 48
                        color: root.selectedSection === index ? "#28282D" : "transparent"
                        radius: 10

                        Row {
                            anchors { left: parent.left; leftMargin: 16; verticalCenter: parent.verticalCenter }
                            spacing: 12
                            Text { text: model.icon; font.pixelSize: 18 }
                            Text { text: model.name; font.pixelSize: 15; color: "#F0F0F2"; font.weight: root.selectedSection === index ? Font.SemiBold : Font.Normal }
                        }

                        TapHandler { onTapped: root.selectedSection = index }
                    }
                }
            }
        }

        // Content panel
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#0D0D0F"

            ScrollView {
                anchors { fill: parent; margins: 16 }

                Column {
                    width: parent.width
                    spacing: 16

                    Loader {
                        width: parent.width
                        sourceComponent: {
                            switch(root.selectedSection) {
                                case 0: return displaySection
                                case 3: return privacySection
                                case 4: return securitySection
                                case 7: return aboutSection
                                default: return stubSection
                            }
                        }
                    }
                }
            }
        }
    }

    // ── Section: Display ──────────────────────────────────────────────────────
    Component {
        id: displaySection
        Column {
            spacing: 12

            Text { text: "Display"; font.pixelSize: 20; font.weight: Font.Bold; color: "#F0F0F2" }

            SettingsRow {
                label: "Dark Mode"
                control: Switch { checked: root.darkMode; onToggled: root.darkMode = checked }
            }
            SettingsRow {
                label: "Brightness"
                control: Slider {
                    from: 0.1; to: 1.0; value: root.displayBrightness; stepSize: 0.05
                    onValueChanged: root.displayBrightness = value
                }
            }
            SettingsRow {
                label: "Font Size"
                control: Slider {
                    from: 0.8; to: 1.6; value: root.fontSize; stepSize: 0.1
                    onValueChanged: root.fontSize = value
                }
            }
            SettingsRow {
                label: "Refresh Rate"
                control: ComboBox {
                    model: ["60 Hz", "120 Hz", "Auto"]
                    background: Rectangle { radius: 8; color: "#28282D" }
                    contentItem: Text { text: parent.displayText; color: "#F0F0F2"; font.pixelSize: 13; leftPadding: 12 }
                }
            }
        }
    }

    // ── Section: Privacy ──────────────────────────────────────────────────────
    Component {
        id: privacySection
        Column {
            spacing: 12
            Text { text: "Privacy"; font.pixelSize: 20; font.weight: Font.Bold; color: "#F0F0F2" }
            SettingsRow {
                label: "Location Access"
                description: "Allow apps to access your location"
                control: Switch { checked: root.locationAccess; onToggled: root.locationAccess = checked }
            }
            SettingsRow {
                label: "App Permissions"
                control: Text { text: "Manage →"; color: "#4A90E2"; font.pixelSize: 14 }
            }
            SettingsRow {
                label: "Crash Reports"
                description: "Send anonymized crash data"
                control: Switch { checked: false }
            }
        }
    }

    // ── Section: Security ─────────────────────────────────────────────────────
    Component {
        id: securitySection
        Column {
            spacing: 12
            Text { text: "Security"; font.pixelSize: 20; font.weight: Font.Bold; color: "#F0F0F2" }
            SettingsRow {
                label: "Screen Lock"
                control: ComboBox { model: ["PIN", "Pattern", "Biometric", "None"] }
            }
            SettingsRow {
                label: "Encrypted Storage"
                description: "fscrypt active on /data"
                control: Text { text: "✓ Active"; color: "#34D399"; font.pixelSize: 14; font.weight: Font.SemiBold }
            }
            SettingsRow {
                label: "Verified Boot"
                description: "dm-verity on system partition"
                control: Text { text: "✓ Verified"; color: "#34D399"; font.pixelSize: 14; font.weight: Font.SemiBold }
            }
            SettingsRow {
                label: "Developer Mode"
                description: "Enables ADB, root shell"
                control: Switch { checked: root.devMode; onToggled: root.devMode = checked }
            }
        }
    }

    // ── Section: About ────────────────────────────────────────────────────────
    Component {
        id: aboutSection
        Column {
            spacing: 12
            Text { text: "About KAIN_OS"; font.pixelSize: 20; font.weight: Font.Bold; color: "#F0F0F2" }

            Rectangle {
                width: parent.width; radius: 16; color: "#1A1A1E"; height: 160

                Column {
                    anchors.centerIn: parent; spacing: 6
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "KAIN_OS"; font.pixelSize: 28; font.weight: Font.Bold; color: "#4A90E2" }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Version 0.1.0 (Alpha)"; font.pixelSize: 14; color: "#A1A1AA" }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Build 20261028"; font.pixelSize: 12; color: "#52525B" }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Linux 6.6-rt · wlroots 0.17 · Qt 6.6"; font.pixelSize: 11; color: "#52525B" }
                }
            }

            SettingsRow { label: "Kernel Version"; control: Text { text: "6.6.0-kain-rt"; color: "#A1A1AA"; font.pixelSize: 13 } }
            SettingsRow { label: "Build Date";     control: Text { text: "2026-10-28";    color: "#A1A1AA"; font.pixelSize: 13 } }
            SettingsRow { label: "License";        control: Text { text: "MIT / GPL-2.0"; color: "#A1A1AA"; font.pixelSize: 13 } }
        }
    }

    Component {
        id: stubSection
        Text { text: "Section coming soon"; color: "#52525B"; font.pixelSize: 16; padding: 20 }
    }
}

// ── Settings row helper ───────────────────────────────────────────────────────
component SettingsRow: Rectangle {
    required property string label
    property string description: ""
    property var control

    width: parent ? parent.width : 0
    height: description !== "" ? 64 : 52
    radius: 12
    color: "#1A1A1E"

    Row {
        anchors { left: parent.left; right: parent.right; leftMargin: 16; rightMargin: 16; verticalCenter: parent.verticalCenter }

        Column {
            width: parent.width - 120
            spacing: 2
            Text { text: parent.parent.label; font.pixelSize: 15; color: "#F0F0F2" }
            Text { visible: parent.parent.description !== ""; text: parent.parent.description; font.pixelSize: 12; color: "#6B6B6F" }
        }

        Item { width: 8; height: 1 }

        Loader {
            anchors.verticalCenter: parent.verticalCenter
            sourceComponent: parent.parent.control
        }
    }
}
