# Handoff
Use kain-main per Part A over older finish-kain instruction. Commit with git -c user.name=Codex -c user.email=codex@localhost commit. No global config changes.
PowerShell in D:/KAIN CORP/KAIN_OS. WSL2 Ubuntu builds in ~/kain-build to avoid spaces in Buildroot. Check distro with wsl.exe -l -v.
Build native apps with wsl.exe -- bash apps/slint/build-target.sh aarch64 -p kain-apps
Build SD files with wsl.exe -- env SUNXI_DEB=evidence/baseline21/sunxi.deb bash tools/release/build_pine_sd.sh
VM check with python tools/qemu/check_pine_sd.py dist/pine-xnLL0YCn pinephone-1.2
Quick test with python -m pytest -q tests/boot/test_heartbeat_ssim.py
Host suite with make test on Windows (WSL system Python lacks pytest)
See docs/BASELINE_REPORT.md for previous baseline. QEMU virt bypasses board firmware. Check actual PPM/PNG format before review.
apps/slint contains native launcher and SaveIt plus separate Files implementation. apps/web contains browser work. compositor implements Wayland. No verified Firefox guest yet. Download-only archives are not a shipped runtime.
Do not stage unrelated edits, local downloads, images or secrets. Never operate on physical drives.

Use Linux tar or Python zipfile to extract Git snapshots on Windows. Windows tar corrupted Unicode fixture names. WSL temporary files can disappear at shutdown. Native Files QA environment is under ~/kain-build/files-qa with venv, libs/usr/lib/x86_64-linux-gnu and XDG_DATA_HOME pointing to share. See ../LAPTOP_CONSOLE_CHECK.md for OVMF instructions.
