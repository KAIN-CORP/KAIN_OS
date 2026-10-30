// D:\KAIN CORP\KAIN_OS\build\test_sdk_scratch\DemoApp — KAIN_OS Application
import QtQuick 2.15
import QtQuick.Controls 2.15
import "../components"

ApplicationWindow {
    id: root
    visible: true
    title: "D:\KAIN CORP\KAIN_OS\build\test_sdk_scratch\DemoApp"
    width: 480
    height: 720
    color: "#0C1018"

    Rectangle {
        anchors.centerIn: parent
        width: 320
        height: 200
        radius: 16
        color: "#161C2A"
        border.color: "#2D3750"

        Text {
            anchors.centerIn: parent
            text: "D:\KAIN CORP\KAIN_OS\build\test_sdk_scratch\DemoApp\nRunning on KAIN_OS"
            color: "#F5F8FF"
            font.pixelSize: 20
            horizontalAlignment: Text.AlignHCenter
        }
    }
}
