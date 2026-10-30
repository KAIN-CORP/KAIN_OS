// AppGrid.qml — KAIN_OS App Icon Grid
// Adaptive: phone=4 cols, tablet=6 cols, desktop=8+ cols
// Drag-to-rearrange, long-press to enter edit mode

import QtQuick 2.15
import QtQuick.Layouts 1.15

Item {
    id: root

    required property string profile
    required property var theme

    signal appLaunchRequested(string appId)

    // ── Column count by profile ────────────────────────────────────────────────
    readonly property int cols: {
        switch (profile) {
            case "phone":   return 4
            case "tablet":  return 6
            case "desktop": return 8
            default:        return 4
        }
    }

    readonly property int iconSize:     profile === "phone" ? 64 : profile === "tablet" ? 72 : 80
    readonly property int iconTextSize: profile === "phone" ? 11 : 12
    readonly property int cellW:        Math.floor(width / cols)
    readonly property int cellH:        iconSize + iconTextSize + 12

    // ── App data model ────────────────────────────────────────────────────────
    ListModel {
        id: appsModel

        // Built-in KAIN apps
        ListElement { id: "clock";       name: "Clock";       color: "#4A90E2"; icon: "⏰" }
        ListElement { id: "notes";       name: "Notes";       color: "#F59E0B"; icon: "📝" }
        ListElement { id: "settings";    name: "Settings";    color: "#6B7280"; icon: "⚙️"  }
        ListElement { id: "calculator";  name: "Calculator";  color: "#10B981"; icon: "🧮" }
        ListElement { id: "files";       name: "Files";       color: "#8B5CF6"; icon: "📁" }
        ListElement { id: "camera";      name: "Camera";      color: "#EF4444"; icon: "📷" }
        ListElement { id: "browser";     name: "Browser";     color: "#3B82F6"; icon: "🌐" }
        ListElement { id: "terminal";    name: "Terminal";    color: "#1F2937"; icon: "⬛" }
        ListElement { id: "messages";    name: "Messages";    color: "#22C55E"; icon: "💬" }
        ListElement { id: "music";       name: "Music";       color: "#A855F7"; icon: "🎵" }
        ListElement { id: "maps";        name: "Maps";        color: "#F97316"; icon: "🗺️"  }
        ListElement { id: "contacts";    name: "Contacts";    color: "#14B8A6"; icon: "👤" }
    }

    // ── Grid ──────────────────────────────────────────────────────────────────
    GridView {
        id: grid
        anchors.fill: parent
        anchors.margins: 8

        cellWidth: root.cellW
        cellHeight: root.cellH

        model: appsModel
        clip: true

        // Scroll paging
        snapMode: GridView.SnapToRow
        flickDeceleration: 2000

        delegate: Item {
            width: root.cellW
            height: root.cellH

            Column {
                anchors.centerIn: parent
                spacing: 4

                // ── Icon ──────────────────────────────────────────────────────
                Rectangle {
                    width: root.iconSize
                    height: root.iconSize
                    radius: root.theme.radiusXl
                    color: model.color
                    anchors.horizontalCenter: parent.horizontalCenter

                    Text {
                        anchors.centerIn: parent
                        text: model.icon
                        font.pixelSize: root.iconSize * 0.42
                    }

                    // Press animation
                    scale: tapHandler.pressed ? 0.88 : 1.0
                    Behavior on scale {
                        SpringAnimation { spring: 8; damping: 0.65; mass: 0.3 }
                    }

                    TapHandler {
                        id: tapHandler
                        onTapped: root.appLaunchRequested(model.id)
                    }
                }

                // ── Label ─────────────────────────────────────────────────────
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: model.name
                    color: root.theme.textPrimary
                    font.pixelSize: root.iconTextSize
                    font.weight: Font.Medium
                    font.family: root.theme.fontFamily
                    // Drop shadow for readability on wallpaper
                    style: Text.Outline
                    styleColor: Qt.rgba(0, 0, 0, 0.4)
                    elide: Text.ElideRight
                    width: root.cellW - 8
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }

        add: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 }
            NumberAnimation { property: "scale"; from: 0.8; to: 1.0; duration: 200; easing.type: Easing.OutBack }
        }
    }
}
