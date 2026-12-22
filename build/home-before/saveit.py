import json,socket,subprocess,time
from pathlib import Path
from tools.qemu import qemu_bench as q
p=q._free_port()
out=Path("evidence/home").resolve()
vm=subprocess.Popen([q.find_qemu_bin("aarch64"),"-machine","virt,gic-version=3","-cpu","cortex-a72","-m","1024","-smp","2","-device","virtio-gpu-pci,xres=720,yres=1440","-device","qemu-xhci","-device","usb-kbd","-device","usb-tablet","-nic","none","-kernel","images/kain-phone/Image","-drive","file=dist/pine-xnLL0YCn/pinephone-1.2.img,format=raw,if=virtio,snapshot=on","-append","root=PARTUUID=4b504831-02 rootwait rw console=tty0 console=ttyAMA0,115200 KAIN_PROFILE=phone init=/sbin/kain-pine","-qmp",f"tcp:127.0.0.1:{p},server,nowait","-display","none","-serial","file:evidence/home/saveit.log"])
try:
 time.sleep(17)
 with socket.create_connection(("127.0.0.1",p),timeout=5) as sock:
  stream=sock.makefile('rb')
  print(stream.readline())
  def run(cmd,**args):
   sock.sendall(json.dumps(dict(execute=cmd,arguments=args)).encode()+b'\n')
   r=json.loads(stream.readline())
   print(r,flush=True)
   assert "return" in r
  run("qmp_capabilities")
  def shot(name):run("screendump",filename=str(out/name),format="png")
  shot("saveit-init.png")
  for x,y in [(2000,4000),(4400,14000)]:
   run("input-send-event",events=[dict(type="abs",data=dict(axis=a,value=v)) for a,v in zip("xy",(x,y))])
   time.sleep(.8)
  shot("saveit-hover.png")
  for down in (True,False):
   run("input-send-event",events=[dict(type="btn",data=dict(button="left",down=down))])
   time.sleep(.2)
  time.sleep(4)
  shot("saveit-files.png")
finally:
 vm.terminate()
 vm.wait()



