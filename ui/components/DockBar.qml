// DockBar.qml — KAIN_OS Application Dock / Navigation Bar
// Responsive: vertical dock for desktop, horizontal navigation bar for phone/tablet

import QtQuick 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    color: theme.glassPrimary
    radius: theme.radiusLg
    border.color: theme.borderPrimary
    border.width: 0.5

    required property var theme
    required property string profile
    property int orientation: Qt.Horizontal // Qt.Horizontal or Qt.Vertical

    signal launchApp(string appId)

    ListModel {
        id: pinnedApps
        ListElement { appId: "files"; icon: "📁"; name: "Files" }
        ListElement { appId: "notes"; icon: "📝"; name: "Notes" }
        ListElement { appId: "calculator"; icon: "🧮"; name: "Calc" }
        ListElement { appId: "clock"; icon: "⏰"; name: "Clock" }
        ListElement { appId: "settings"; icon: "⚙️"; name: "Settings" }
    }

    Item {
        anchors.fill: parent
        anchors.margins: theme.space2

        RowLayout {
            visible: root.orientation === Qt.Horizontal
            anchors.centerIn: parent
            spacing: theme.space3

            Repeater {
                model: pinnedApps
                delegate: Rectangle {
                    width: 48
                    height: 48
                    radius: theme.radiusMd
                    color: itemHover.containsMouse ? theme.surfaceSecondary : "transparent"

                    Text {
                        anchors.centerIn: parent
                        text: model.icon
                        font.pixelSize: 24
                    }

                    HoverHandler { id: itemHover }
                    TapHandler { onTapped: root.launchApp(model.appId) }
                }
            }
        }

        ColumnLayout {
            visible: root.orientation === Qt.Vertical
            anchors.centerIn: parent
            spacing: theme.space3

            Repeater {
                model: pinnedApps
                delegate: Rectangle {
                    width: 48
                    height: 48
                    radius: theme.radiusMd
                    color: itemHoverV.containsMouse ? theme.surfaceSecondary : "transparent"

                    Text {
                        anchors.centerIn: parent
                        text: model.icon
                        font.pixelSize: 24
                    }

                    HoverHandler { id: itemHoverV }
                    TapHandler { onTapped: root.launchApp(model.appId) }
                }
            }
        }
    }
}
