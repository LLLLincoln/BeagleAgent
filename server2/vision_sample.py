"""Generate a small test raster with a random six-digit label in RAM."""
import base64
import random
import secrets
import struct
import zlib

GLYPHS=("111101101101111","010110010010111","111001111100111","111001111001111","101101111001001",
        "111100111001111","111100111101111","111001001001001","111101111101111","111101111001111")


def sample(pink=False,seed=None):
    rng=secrets.SystemRandom() if seed is None else random.Random(seed)
    code="".join(rng.sample("0123456789",6))
    marked=rng.randrange(6) if pink else -1
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data))
    rows=[]
    for y in range(9):
        line="00"+"00".join(GLYPHS[int(d)][(y-2)*3:(y-1)*3] if 2<=y<7 else "000" for d in code)+"00"
        scan=b"".join((b"\x18\x29\x40" if x=="1" else b"\xff\x86\xb3" if
            pink and 1<=y<=7 and (i-1)//5==marked else b"\xff\xff\xff")*24 for i,x in enumerate(line))
        rows.append((b"\x00"+scan)*24)
    header=struct.pack(">IIBBBBB",len(line)*24,len(rows)*24,8,2,0,0,0)
    body=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",header)+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b"")
    return "data:image/png;base64,"+base64.b64encode(body).decode("ascii"),code+(code[marked] if pink else "")
