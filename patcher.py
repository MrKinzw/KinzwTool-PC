"""نفس خطوات Patcher.kt / Patcher.swift."""
import struct

CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}
ALT = bytes.fromhex("000000716d703461000000000000000100000000000000000002001000000000bb8000000000003965736473000000000380808028000200048080801a401500000000029374000293740580808008118004c0400020000680808001020000001462747274000000000002937400029374")
SILENCE = bytes.fromhex("211004608c1c")
EXTRA, LAST = 17, 992

def be(*v): return struct.pack(f">{len(v)}I", *v)
def u32(b, o): return struct.unpack_from(">I", b, o)[0]
def put(b, o, v): struct.pack_into(">I", b, o, v)
def table(b, start, w): return [[u32(b, start + 4 * (w * i + j)) for j in range(w)] for i in range(u32(b, start - 4))]
def pack(head, rows): return bytearray(head + be(len(rows)) + b"".join(be(*r) for r in rows))

class Box:
    def __init__(self, kind, body=b"", kids=None, pos=0, size=0):
        self.kind, self.body, self.kids, self.pos, self.size = kind, bytearray(body), kids or [], pos, size
    def build(self):
        b = b"".join(k.build() for k in self.kids) if self.kind in CONTAINERS else bytes(self.body)
        return be(len(b) + 8) + self.kind + b
    def find(self, *path):
        box = self
        for n in path:
            box = next((k for k in box.kids if k.kind == n), None) if box else None
        return box
    def need(self, *path):
        box = self.find(*path)
        if box is None: raise ValueError("ناقص: " + path[-1].decode())
        return box

def parse(d):
    pos, out = 0, []
    while pos + 8 <= len(d):
        size, head, kind = u32(d, pos), 8, bytes(d[pos + 4:pos + 8])
        if size == 1: size, head = struct.unpack_from(">Q", d, pos + 8)[0], 16
        elif size == 0: size = len(d) - pos
        if size < head or pos + size > len(d): raise ValueError("ملف تالف")
        body = d[pos + head:pos + size]
        cont = kind in CONTAINERS
        out.append(Box(kind, b"" if cont else body, parse(body) if cont else None, pos, size))
        pos += size
    return out

def patch(src, dst):
    with open(src, "rb") as f: data = f.read()
    top = parse(data)
    moov = next((b for b in top if b.kind == b"moov"), None)
    if not moov or any(b.kind == b"moof" for b in top): raise ValueError("يلزم MP4 عادي")
    traks = [k for k in moov.kids if k.kind == b"trak"]
    kind = lambda t: bytes(t.need(b"mdia", b"hdlr").body[8:12])
    if sorted(map(kind, traks)) != [b"soun", b"vide"]: raise ValueError("يلزم مسار فيديو واحد ومسار صوت واحد")
    audio = next(t for t in traks if kind(t) == b"soun")
    video = next(t for t in traks if kind(t) == b"vide")
    stbl = audio.need(b"mdia", b"minf", b"stbl")
    mvhd, tkhd = moov.need(b"mvhd"), audio.need(b"tkhd")
    mdhd, stsd = audio.need(b"mdia", b"mdhd"), stbl.need(b"stsd")
    if mvhd.body[0] or tkhd.body[0] or mdhd.body[0] or u32(mdhd.body, 12) != 48000 \
            or stsd.body[12:16] != b"mp4a" or b"\x11\x90" not in stsd.body:
        raise ValueError("الصوت لازم AAC 48kHz ستيريو")

    media_time = 2048
    e = audio.find(b"edts", b"elst")
    if e and e.body[0] == 0:
        media_time = next((r[1] for r in table(e.body, 8, 3) if r[1] != 0xFFFFFFFF), media_time)
    elst = Box(b"elst", be(0, 1, 0, media_time, 0x10000))
    audio.kids = [k for k in audio.kids if k.kind != b"edts"]
    audio.kids.insert(1, Box(b"edts", kids=[elst]))

    head, moved = bytearray(), []
    for b in top:
        if b.kind != b"moov":
            moved.append((b.pos, b.pos + b.size, len(head) - b.pos))
            head += data[b.pos:b.pos + b.size]
    first_new = len(head) + 8
    head += be(8 + EXTRA * len(SILENCE)) + b"mdat" + SILENCE * EXTRA

    for t in traks:
        for box in t.need(b"mdia", b"minf", b"stbl").kids:
            if box.kind not in (b"stco", b"co64"): continue
            fmt, step = (">I", 4) if box.kind == b"stco" else (">Q", 8)
            for i in range(u32(box.body, 4)):
                o = 8 + i * step
                old = struct.unpack_from(fmt, box.body, o)[0]
                shift = next(m[2] for m in moved if m[0] <= old < m[1])
                struct.pack_into(fmt, box.body, o, old + shift)

    stsz = stbl.need(b"stsz")
    count, fixed = u32(stsz.body, 8), u32(stsz.body, 4)
    sizes = [fixed or u32(stsz.body, 12 + 4 * i) for i in range(count)] + [len(SILENCE)] * EXTRA
    stsz.body = bytearray(be(0, 0, len(sizes), *sizes))

    stts_box = stbl.need(b"stts")
    stts = table(stts_box.body, 8, 2)
    old_last = stts[-1][1]
    stts[-1][0] -= 1
    stts_box.body = pack(be(0), [r for r in stts if r[0]] + [[1, LAST], [EXTRA, 1024]])
    duration = u32(mdhd.body, 16) - old_last + LAST + EXTRA * 1024
    put(mdhd.body, 16, duration)

    chunks = stbl.find(b"stco") or stbl.need(b"co64")
    n = u32(chunks.body, 4)
    fmt = ">II" if chunks.kind == b"stco" else ">QQ"
    chunks.body += struct.pack(fmt, first_new, first_new + 9 * len(SILENCE))
    put(chunks.body, 4, n + 2)
    stsc_box = stbl.need(b"stsc")
    stsc = table(stsc_box.body, 8, 3)
    sbgp = stbl.find(b"sbgp")
    if sbgp and sbgp.body[0] == 0:
        sbgp.body = pack(bytes(sbgp.body[0:8]), table(sbgp.body, 12, 2) + [[EXTRA, 0]])

    movie = int((duration - media_time) * u32(mvhd.body, 12) / 48000 + 0.5)
    put(mvhd.body, 16, max(movie, u32(mvhd.body, 16)))
    put(tkhd.body, 20, movie)
    put(elst.body, 8, movie)

    clone = parse(audio.build())[0]
    put(clone.need(b"tkhd").body, 12, 3)
    clone.need(b"mdia", b"minf", b"stbl", b"stsc").body = pack(be(0), stsc + [[n + 1, 9, 1], [n + 2, 8, 1]])
    put(tkhd.body, 12, 2)
    put(video.need(b"tkhd").body, 12, 1)
    stsc_box.body = pack(be(0), stsc + [[n + 1, 9, 1], [n + 2, 8, 2]])
    stsd.body = bytearray(be(0, 2) + bytes(stsd.body[8:]) + ALT)
    put(mvhd.body, len(mvhd.body) - 4, 4)

    others = [k for k in moov.kids if k.kind != b"trak"]
    others[1:1] = [video, audio, clone]
    moov.kids = others
    with open(dst, "wb") as f: f.write(bytes(head) + moov.build())
