"""Generate relative review links and thumbnails without altering guest captures."""
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[2]
evidence = root / "evidence/baseline21"
index = root / "docs/review/index.html"
index.parent.mkdir(exist_ok=True)
html = ["""<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>KAIN_OS guest review</title>
<style>
body{background:#090a0e;color:#f3f6fc;font:16px system-ui;margin:4vw}
a{color:#66eddf}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr));gap:16px}
img{display:block;max-width:100%;max-height:50vh;margin:8px auto}
</style><h1>KAIN_OS guest review</h1>
<p>21 December 2026 · x86 desktop VM at six viewport sizes. The labels indicate requested themes. A capture can show a stale window or a blank frame. Select a frame for the original.</p>
<a href="../../evidence/baseline21/review.png">Boot and ARM64 review</a>"""]
for group in sorted(evidence.glob("apps-[0-9]*")):
    frames = sorted(group.glob("*.png"))
    if not frames:
        continue
    html.append(f"<h2>{group.name[5:]}</h2><section>")
    sheet = Image.new("RGB",(1190, 208*((len(frames)+6)//7)), "#292a30")
    draw = ImageDraw.Draw(sheet)
    for i, frame in enumerate(frames):
        url = "../../" + frame.relative_to(root).as_posix()
        html.append(f'<a href="{url}">{frame.stem}<img loading=lazy alt="{frame.stem}" src="{url}"></a>')
        x,y = i%7*170, i//7*208
        with Image.open(frame) as im:
            im.thumbnail((168,185))
            sheet.paste(im,(x,y))
        draw.text((x,y+188),frame.stem)
    sheet.save(evidence / (group.name+".png"))
    html.append("</section>")
index.write_text("\n".join(html)+"</html>\n", encoding="utf8")
