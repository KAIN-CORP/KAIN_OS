"""Capture actual guest windows. A frame alone does not prove that the app launched."""
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import qemu_bench as q

SIZES = [(390,844),(768,1280),(820,1180),(1180,820),(1366,768),(1920,1080)]
APPS = "settings files terminal phone messages notes camera clock calculator store continuum installer web".split()


def capture(size):
    w,h = size
    dest = q.ROOT_DIR / "evidence" / "baseline21" / f"apps-{w}x{h}"
    dest.mkdir(parents=True,exist_ok=True)
    root = q.ROOT_DIR / "images" / "kain-desktop"
    mon,ser = q._free_port(),q._free_port()
    err = dest / "stderr.log"
    cmd = [q.find_qemu_bin("x86_64"), "-machine","q35","-m","1024","-smp","2","-vga","none",
           "-device",f"virtio-gpu-pci,xres={w},yres={h}","-nic","none","-display","none",
           "-kernel",str(root/"bzImage"),"-drive",f"file={root/'rootfs.ext4'},format=raw,if=virtio,snapshot=on",
           "-append","root=/dev/vda rw console=ttyS0,115200 console=tty0",
           "-monitor",f"tcp:127.0.0.1:{mon},server,nowait",
           "-serial",f"tcp:127.0.0.1:{ser},server,nowait"]
    with err.open("wb") as log, (dest/"serial.log").open("w",encoding="utf8") as serial:
        proc = subprocess.Popen(cmd, stderr=log)
        try:
            sock,buf,login = q._wait_for_serial_connect_and_login(proc,ser,err,90,"matrix")
            serial.write(buf)
            if not login:
                raise RuntimeError("no login")
            sock.sendall(b"root\n")
            time.sleep(2)
            def run(command):
                sock.sendall((command+"; echo KAIN_'END'\n").encode())
                result = q._read_serial_until(sock,"","KAIN_END",18)
                serial.write(result)
                serial.flush()
                if "KAIN_END" not in result:
                    raise RuntimeError(str(size)+" guest timeout")
                return result
            run("export WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/run/user/1000; i=0; while [ ! -s /tmp/kain-shell-layout.report ] && [ $i -lt 20 ]; do sleep 0.5; i=$((i+1)); done; ls /usr/bin/kain-*")
            for theme in ("dark","light"):
                for app in ["shell"]+APPS:
                    result=run(f"if test -x /usr/bin/kain-{app}; then KAIN_THEME={theme} /usr/bin/kain-{app} >/tmp/capture.log 2>&1 & pid=$!; sleep 2; if kill -0 $pid; then echo APP_'RUNNING'; fi; cat /tmp/capture.log; fi")
                    if "APP_RUNNING" in result:
                        q._send_hmp(mon,f'screendump "{(dest / (theme+"-"+app+".png")).as_posix()}" -f png')
                        run("kill $pid; wait $pid")
                    else:
                        print(size,theme,app,"unavailable",flush=True)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(capture,SIZES))
