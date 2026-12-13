# KAIN_OS Application Status

This catalog separates applications built into the Linux image from features that exist only in the Windows host simulator. QEMU app launches do not establish physical hardware support or production readiness. The detailed data-source and runtime audit is in [APP_REALITY.md](APP_REALITY.md).

## Native Linux/Wayland apps with QEMU evidence

| App | Current verified behavior | Important limits |
|---|---|---|
| Shell | Native Slint shell, profile layouts tested in QEMU | QEMU profile is not a device-specific shell/driver validation |
| Settings | Reads selected live system data; stores preferences | Several hardware controls and integrations are incomplete |
| Files | Lists real directories and reports filesystem capacity | File mutation, previews, and thumbnails are incomplete |
| Terminal | Opens a POSIX PTY and interactive shell | Full-screen VT terminal behavior is incomplete |
| Notes | Saves local text files | Encryption and sync are not implemented |
| Clock | Reads system time and runs local timers | Background wake alarms are incomplete |
| Calculator | Handles basic arithmetic and stores history | Scientific functions are incomplete |
| Camera | Probes V4L2 devices | No live camera capture/viewfinder is verified |
| Phone and Messages | Probe modem state and store local records | Radio/SMS/calls use clearly labeled no-modem states; no telephony is verified |
| Web | WebKitGTK browser runs in QEMU | Hardware acceleration, sandbox integration, and broader web compatibility remain open |

QEMU evidence and exact runtime distinctions are linked from [APP_REALITY.md](APP_REALITY.md). These apps have not been verified on physical hardware.

## Third-party package installation status

The `.kaip` development package manager can search, publish, verify, install, list, and remove packages from a local static repository or an HTTPS repository. It requires an explicitly trusted publisher public key; repository metadata alone is not trusted. Example:

```sh
python3 sdk/cli/kain_pkg.py --repo-url https://packages.example.org/ \
  --trusted-key /etc/kain/keys/publisher.pem search
python3 sdk/cli/kain_pkg.py --repo-url https://packages.example.org/ \
  --trusted-key /etc/kain/keys/publisher.pem install org.example.app
```

This is currently SDK tooling, not an app-store feature shipped and launched from the KAIN live image. Installing a package does not prove its app can run: a compatible runtime, shell launch integration, permission prompts, and production publisher-key provisioning still need to be integrated and tested in a release image. Do not treat the current package flow as a finished consumer app store.

## Host simulator only

Mail, Calendar, Docs, Sheets, Slides, Music, Maps, Store, Health, Reader, Weather, and Shield GUI features run in the host simulator or are planning/mock interfaces. They are not native Linux Wayland apps in the current live image unless explicitly identified as such in the detailed audit.

## Claims not established

- The repository does not ship 32 production-ready apps with universal hardware support.
- QEMU screenshots do not prove that every listed feature or hardware integration works.
- Application sandboxing is not automatically enforced for every app launch by the compositor yet.
- A package signature or app artifact does not certify app completeness or production security.
