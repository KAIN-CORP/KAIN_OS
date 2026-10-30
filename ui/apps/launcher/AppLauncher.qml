// AppLauncher.qml — Full-screen app drawer/launcher view
// Search apps, filter by category, launch app

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import "../../components"

Item {
    id: root
    width: parent.width
    height: parent.height

    required property string profile
    required property var theme
    property string targetApp: ""

    signal closed()

    Rectangle {
        anchors.fill: parent
        color: theme.backgroundOverlay

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: theme.space4
            spacing: theme.space3

            // Top bar with Search and Close
            RowLayout {
                Layout.fillWidth: true
                spacing: theme.space3

                TextField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholderText: "Search apps, files, or settings..."
                    color: root.theme.textPrimary
                    font.pixelSize: root.theme.fontSizeBody
                    background: Rectangle {
                        color: root.theme.surfaceSecondary
                        radius: root.theme.radiusMd
                        border.color: root.theme.borderPrimary
                        border.width: 1
                    }
                }

                KainButton {
                    text: "Close"
                    variant: "secondary"
                    theme: root.theme
                    onClicked: root.closed()
                }
            }

            // Grid of apps
            AppGrid {
                Layout.fillWidth: true
                Layout.fillHeight: true
                profile: root.profile
                theme: root.theme
                onAppLaunchRequested: (appId) => {
                    console.log("Launching application: " + appId)
                    root.closed()
                }
            }
        }
    }
}
