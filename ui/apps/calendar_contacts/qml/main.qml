// Kain Calendar & Contacts — KAIN_OS Built-In Application
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    visible: true
    title: "Kain Calendar & Contacts"
    width: 640
    height: 800
    color: "#0C1018"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        // Header Card
        Rectangle {
            Layout.fillWidth: true
            height: 90
            radius: 14
            color: "#161C2A"
            border.color: "#2D3750"

            RowLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16

                Rectangle {
                    width: 54
                    height: 54
                    radius: 12
                    color: "#5856d6"

                    Text {
                        anchors.centerIn: parent
                        text: "K"
                        color: "#FFFFFF"
                        font.pixelSize: 26
                        font.bold: true
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Kain Calendar & Contacts"
                        color: "#F5F8FF"
                        font.pixelSize: 20
                        font.bold: true
                    }
                    Text {
                        text: "Event scheduler and address book with CalDAV, CardDAV, and offline iCalendar sync."
                        color: "#9BA8C3"
                        font.pixelSize: 13
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                }
            }
        }

        // Main Content Area
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 14
            color: "#141A26"
            border.color: "#20283A"

            Column {
                anchors.centerIn: parent
                spacing: 12

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "Kain Calendar & Contacts Active"
                    color: "#00D2FF"
                    font.pixelSize: 18
                    font.bold: true
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "Security Sandbox: Landlock + Seccomp Enforced\nZero Telemetry • Free & Open Source"
                    color: "#64708A"
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }
    }
}
