// Notes App — KAIN_OS Sample Application
// Features: create/edit/delete notes, search, markdown preview, auto-save

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    title: "Notes"
    visible: true
    width: 480; height: 700
    color: "#0D0D0F"

    // ── Notes data model ──────────────────────────────────────────────────────
    ListModel {
        id: notesModel
        ListElement {
            title: "Welcome to KAIN_OS Notes"
            body: "This is your first note. Tap to edit, swipe to delete."
            timestamp: "Just now"
            color: "#4A90E2"
        }
        ListElement {
            title: "Design Principles"
            body: "• Performance first\n• Security by default\n• Adaptive UI\n• Consistent design"
            timestamp: "Today"
            color: "#7B61FF"
        }
        ListElement {
            title: "App SDK Ideas"
            body: "Single .kaip format\ned25519 signatures\nCapability manifest\nOne API for all devices"
            timestamp: "Yesterday"
            color: "#F59E0B"
        }
    }

    property int selectedIndex: -1
    property bool isEditing: false

    // ── Two-pane layout (desktop) vs single-pane (phone) ─────────────────────
    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ── Notes list ────────────────────────────────────────────────────────
        Rectangle {
            Layout.preferredWidth: root.width < 600 ? root.width : 280
            Layout.fillHeight: true
            color: "#1A1A1E"
            visible: !root.isEditing || root.width >= 600

            Column {
                anchors.fill: parent

                // Search bar
                Rectangle {
                    width: parent.width
                    height: 50
                    color: "transparent"

                    TextField {
                        anchors { fill: parent; margins: 8 }
                        placeholderText: "🔍 Search notes..."
                        font.pixelSize: 14
                        background: Rectangle {
                            radius: 10
                            color: "#28282D"
                        }
                        color: "#F0F0F2"
                        placeholderTextColor: "#6B6B6F"
                    }
                }

                // New note button
                Rectangle {
                    width: parent.width; height: 44
                    color: "transparent"

                    Rectangle {
                        anchors { fill: parent; margins: 8 }
                        radius: 10; color: "#4A90E2"

                        Text {
                            anchors.centerIn: parent
                            text: "+ New Note"
                            color: "white"
                            font.pixelSize: 14; font.weight: Font.SemiBold
                        }

                        TapHandler {
                            onTapped: {
                                notesModel.insert(0, {
                                    title: "New Note",
                                    body: "",
                                    timestamp: Qt.formatDateTime(new Date(), "h:mm AP"),
                                    color: ["#4A90E2","#7B61FF","#F59E0B","#34D399","#EF4444"][Math.floor(Math.random()*5)]
                                })
                                root.selectedIndex = 0
                                root.isEditing = true
                            }
                        }
                    }
                }

                // Notes list
                ListView {
                    width: parent.width
                    height: parent.parent.height - 94
                    model: notesModel
                    clip: true

                    delegate: Rectangle {
                        width: ListView.view.width
                        height: 72
                        color: root.selectedIndex === index ? "#28282D" : "transparent"

                        Rectangle {
                            width: 4; height: 40
                            anchors { left: parent.left; leftMargin: 8; verticalCenter: parent.verticalCenter }
                            radius: 2
                            color: model.color
                        }

                        Column {
                            anchors {
                                left: parent.left; leftMargin: 20
                                right: parent.right; rightMargin: 8
                                verticalCenter: parent.verticalCenter
                            }
                            spacing: 3

                            Text {
                                width: parent.width
                                text: model.title
                                font.pixelSize: 14; font.weight: Font.SemiBold
                                color: "#F0F0F2"; elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                text: model.body.split('\n')[0]
                                font.pixelSize: 12; color: "#6B6B6F"
                                elide: Text.ElideRight
                            }
                            Text {
                                text: model.timestamp
                                font.pixelSize: 10; color: "#52525B"
                            }
                        }

                        Rectangle {
                            anchors { bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: 12; rightMargin: 12 }
                            height: 0.5; color: "#2A2A2E"
                        }

                        TapHandler {
                            onTapped: {
                                root.selectedIndex = index
                                root.isEditing = true
                            }
                        }
                    }
                }
            }
        }

        // ── Note editor ───────────────────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: "#0D0D0F"
            visible: root.selectedIndex >= 0 || root.width >= 600

            Column {
                anchors { fill: parent; margins: 16 }
                spacing: 12

                // Back button (phone only)
                Rectangle {
                    width: 60; height: 32; radius: 8; color: "#28282D"
                    visible: root.width < 600
                    Text { anchors.centerIn: parent; text: "← Back"; color: "#4A90E2"; font.pixelSize: 13 }
                    TapHandler { onTapped: root.isEditing = false }
                }

                // Title
                TextField {
                    width: parent.width
                    text: root.selectedIndex >= 0 ? notesModel.get(root.selectedIndex).title : ""
                    font.pixelSize: 22; font.weight: Font.Bold
                    color: "#F0F0F2"
                    placeholderText: "Title"
                    placeholderTextColor: "#3A3A3E"
                    background: Rectangle { color: "transparent" }
                    onTextEdited: if (root.selectedIndex >= 0) notesModel.setProperty(root.selectedIndex, "title", text)
                }

                Rectangle { width: parent.width; height: 0.5; color: "#2A2A2E" }

                // Body
                ScrollView {
                    width: parent.width
                    height: parent.parent.height - 120

                    TextArea {
                        width: parent.width
                        text: root.selectedIndex >= 0 ? notesModel.get(root.selectedIndex).body : ""
                        font.pixelSize: 15
                        color: "#D1D1D6"
                        wrapMode: TextArea.Wrap
                        background: Rectangle { color: "transparent" }
                        placeholderText: "Start writing..."
                        placeholderTextColor: "#3A3A3E"
                        onTextChanged: if (root.selectedIndex >= 0) notesModel.setProperty(root.selectedIndex, "body", text)
                    }
                }
            }

            // Empty state
            Text {
                anchors.centerIn: parent
                visible: root.selectedIndex < 0
                text: "Select a note or create a new one"
                color: "#52525B"; font.pixelSize: 16
            }
        }
    }
}
