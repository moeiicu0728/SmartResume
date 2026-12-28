"""从现有品牌矢量图生成 Windows 图标和精确卸载清单。"""
import struct
from pathlib import Path
import pymupdf

root = Path(__file__).resolve().parents[2]
work = root / ".local/desk"
image = work / "image"
with pymupdf.open(root / "frontend/public/mark.svg") as doc:
    frames = []
    table = bytearray()
    sizes = [16, 32, 48, 64, 128, 256]
    offset = 6+16*len(sizes)
    for n in sizes:
        scale = n/40
        raw = doc[0].get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=True).tobytes("png")
        table.extend(struct.pack("<4B2H2I",n%256,n%256,0,0,1,32,len(raw),offset))
        offset += len(raw)
        frames.append(raw)
    (work/"mark.ico").write_bytes(struct.pack("<3H",0,1,len(frames))+table+b"".join(frames))

with (work/"uninstall.nsh").open("w",encoding="utf-8-sig") as out:
    dirs = []
    for p in image.rglob("*"):
        relative = str(p.relative_to(image))
        if "$" in relative or p.is_symlink() or p.name in {".env","instance.bin","mysql.log"}:
            raise ValueError(relative)
        if p.is_dir():
            dirs.append(relative)
        else:
            print(f'Delete "$INSTDIR\\{relative}"',file=out)
    if not (image/"SmartResume.exe").exists():
        print('Delete "$INSTDIR\\SmartResume.exe"',file=out)
    for d in sorted(dirs,key=len,reverse=True):
        print(f'RMDir "$INSTDIR\\{d}"',file=out)
