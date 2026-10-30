// NotificationOverlay.qml — KAIN_OS Notification Drawer / Overlay
// Displays system and application push notifications

import QtQuick 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    width: maxWidth
    height: Math.min(contentCol.implicitHeight + 24, 400)
    visible: isOpen
    color: theme.glassPrimary
    radius: theme.radiusLg
    border.color: theme.borderPrimary
    border.width: 1

    required property var theme
    property real maxWidth: 360
    property bool isOpen: false

    function toggle() {
        isOpen = !isOpen
    }

    function addNotification(title, message, icon) {
        notificationModel.insert(0, { title: title, message: message, icon: icon, time: "Just now" })
        isOpen = true
    }

    ListModel {
        id: notificationModel
        ListElement { title: "System Update"; message: "KAIN_OS v0.1.0 ready for atomic installation"; icon: "⚡"; time: "10m ago" }
        ListElement { title: "Security Guard"; message: "All app sandboxes verified in Landlock tier 3"; icon: "🛡️"; time: "1h ago" }
        ListElement { title: "Battery Health"; message: "Power pacing active (120Hz display dynamic switch)"; icon: "🔋"; time: "2h ago" }
    }

    ColumnLayout {
        id: contentCol
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            Text {
                text: "Notifications"
                font.bold: true
                font.pixelSize: theme.fontSizeH3
                color: theme.textPrimary
            }
            Item { Layout.fillWidth: true }
            Text {
                text: "Clear All"
                font.pixelSize: theme.fontSizeCaption
                color: theme.accentPrimary
                TapHandler { onTapped: notificationModel.clear() }
            }
        }

        ListView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: notificationModel
            clip: true
            spacing: 6

            delegate: Rectangle {
                width: ListView.view.width
                height: 56
                radius: theme.radiusMd
                color: theme.surfaceSecondary

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 8

                    Text {
                        text: model.icon
                        font.pixelSize: 20
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2
                        Text {
                            text: model.title
                            font.bold: true
                            font.pixelSize: theme.fontSizeBodySm
                            color: theme.textPrimary
                            elide: Text.ElideRight
                        }
                        Text {
                            text: model.message
                            font.pixelSize: theme.fontSizeCaption
                            color: theme.textSecondary
                            elide: Text.ElideRight
                        }
                    }

                    Text {
                        text: model.time
                        font.pixelSize: 10
                        color: theme.textTertiary
                    }
                }
            }
        }
    }
}
