import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"D:\KAIN CORP\KAIN_OS")
sys.path.insert(0, str(ROOT))
from services.auth.kain_authd import KainAuthDaemon, serve  # noqa: E402
from services.auth.virtual_fprint import VirtualFingerprintDevice  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    d = KainAuthDaemon(Path(tmp) / "store.json", virtual_device=VirtualFingerprintDevice())
    d.set_pin("kain", "730415")
    srv = serve(d, port=0, token="tok")
    port = srv.getsockname()[1]
    env = {**os.environ, "KAIN_AUTHD_PORT": str(port), "KAIN_AUTHD_TOKEN": "tok", "PAM_USER": "kain"}
    bridge = str(ROOT / "build" / "packages" / "kain-authd" / "kain-pam-bridge")

    def run(secret):
        return subprocess.run([sys.executable, bridge], input=secret + "\n", text=True,
                              env=env, capture_output=True).returncode

    ok = run("730415")
    bad = run("999999")
    empty = run("")
    srv.close()
    print(f"PAM bridge correct PIN exit={ok} (expect 0)")
    print(f"PAM bridge wrong PIN   exit={bad} (expect 1)")
    print(f"PAM bridge empty       exit={empty} (expect 1)")
    assert ok == 0 and bad == 1 and empty == 1
    print("PAM BRIDGE TEST PASS")
