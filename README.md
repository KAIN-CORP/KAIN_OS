# KAIN_OS

KAIN_OS is an experimental operating system project with Linux image builds, a desktop shell, system services, and device profiles. The repository also includes a Windows simulator and Android launcher tooling.

## Getting started

For the Windows or Linux desktop simulator, install Python 3 and run

```bash
python tools/simulator/kain_live_desktop.py
```

On Windows, `setup.bat` opens the simulator and installation guidance menu. For Linux image builds, use a Linux or WSL2 environment with the dependencies described in the build guide. The Makefile provides targets such as `make all` and `make qemu`.

## Project map

- `apps/`, `shell/` and `compositor/` contain the interface and applications.
- `services/` contains system services.
- `build/`, `boot/` and `kernel/` contain image and boot tooling.
- `sdk/` contains shared interfaces for application development.
- `docs/` records architecture, device support and verification evidence.

## Documentation

- [Build and flash guide](docs/BUILD_AND_FLASH.md)
- [Feature register](docs/FEATURES.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Known limits](docs/KNOWN_LIMITS.md)
- [Contributing](CONTRIBUTING.md) and [security policy](SECURITY.md)

Large disk images are distributed separately when available. Device support varies. Review the device guides and back up data before changing boot media.

## License

See [LICENSE](LICENSE) and [third party notices](THIRD_PARTY_NOTICES.md).
