// HomeScreen.qml — KAIN_OS Home/Desktop screen
// Adaptive: watch=minimal clock, phone=app icons, desktop=taskbar+widgets

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Item {
    id: root
    width: parent.width
    height: parent.height

    required property string profile
    required property var theme

    signal appLaunchRequested(string appId)

    // ── Background ────────────────────────────────────────────────────────────
    Rectangle {
        anchors.fill: parent
        color: theme.backgroundPrimary

        // Subtle gradient overlay
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: Qt.rgba(0, 0, 0, 0.0) }
            GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.15) }
        }
    }

    // ── Watch profile: large clock only ───────────────────────────────────────
    Loader {
        active: root.profile === "watch"
        anchors.centerIn: parent
        sourceComponent: WatchFace { theme: root.theme }
    }

    // ── Phone / Tablet / Desktop: app grid ────────────────────────────────────
    Loader {
        active: root.profile !== "watch"
        anchors.fill: parent
        anchors.topMargin: root.profile === "desktop" ? 40 : 20
        anchors.bottomMargin: root.profile === "desktop" ? 8 : 80

        sourceComponent: AppGrid {
            profile: root.profile
            theme: root.theme
            onAppLaunchRequested: (id) => root.appLaunchRequested(id)
        }
    }

    // ── Clock widget (phone/tablet: top center) ────────────────────────────────
    Loader {
        active: root.profile === "phone" || root.profile === "tablet"
        anchors {
            horizontalCenter: parent.horizontalCenter
            top: parent.top
            topMargin: 48
        }

        sourceComponent: ClockWidget {
            theme: root.theme
            compact: root.profile === "phone"
        }
    }
}
