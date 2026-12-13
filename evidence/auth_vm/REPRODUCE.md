# Auth in-VM proof reproduction (`evidence/auth_vm`)

Environment: Windows host, QEMU 11.1 (`C:\Program Files\qemu`), KAIN Linux image
`images/kain-desktop/{bzImage,rootfs.ext4}` (kernel 6.12.121).

1. Build the static Rust proof harness (WSL Ubuntu, Rust 1.100.1):
   `cd services/auth/rust-bench && RUSTFLAGS='-C target-feature=+crt-static' cargo build --release --bin kain-auth-proof`
2. Copy `images/kain-desktop/rootfs.ext4` to a scratch file and inject
   `/usr/bin/kain-auth-proof` + `/etc/kain/proof-init.sh` (mode 0755, uid/gid 0) with `debugfs` (no root needed on an image file).
3. Boot with the KAIN kernel and the proof init:
   ```
   qemu-system-x86_64 -machine q35,accel=tcg -cpu max -smp 4 -m 2048 \
     -kernel images/kain-desktop/bzImage \
     -drive file=<scratch-rootfs>,format=raw,if=virtio,snapshot=on \
     -append "root=/dev/vda rw console=ttyS0 init=/etc/kain/proof-init.sh" \
     -device virtio-rng-pci -device virtio-net-pci,netdev=net0 -netdev user,id=net0 \
     -display none -serial file:serial_auth_proof.log -no-reboot
   ```
4. The proof runs as PID 1/root inside the VM and powers off. Evidence:
   `serial_auth_proof.log` (14/14 PASS), `kain-auth-proof.rs`, `proof-init.sh`.

PAM bridge test (host, against the real daemon socket):
`python build/qemu_auth/test_pam_bridge.py` → correct PIN 0, wrong PIN 1, empty 1.

NOT verified in the VM: PAM login (the image has no PAM stack), polkit, D-Bus
service, fprintd hardware, TPM2/LUKS2, Slint screens.
