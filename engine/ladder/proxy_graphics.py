"""Text inside an AutoCAD proxy graphic: the picture a custom object (AutoCAD Mechanical's parts list, balloon, notes) keeps for
programs that do not know the object (D-78). Only the text records are read: 10 (text) and 11 (text2), each with its position.
The format is AutoCAD's public proxy-entity graphics stream: [total size, number of records], then per record [size, type, data]."""
import struct


def texts(hexstr):
    """[dict(text, x, y)] from a proxy graphic given as the hex string LibreDWG writes ('preview'); [] when there is none"""
    try:
        b = bytes.fromhex(hexstr or '')
    except ValueError:
        return []
    out = []
    if len(b) < 8: return out
    n = struct.unpack_from('<i', b, 4)[0]
    off = 8
    for _ in range(max(0, min(n, 100000))):
        if off + 8 > len(b): break
        size, op = struct.unpack_from('<ii', b, off)
        if size < 8 or off + size > len(b): break
        body = b[off + 8: off + size]
        if op in (10, 11) and len(body) > 72:
            x, y, _ = struct.unpack_from('<ddd', body, 0)
            raw = body[96 if op == 10 else 72:]
            s = raw.split(b'\x00', 1)[0].decode('latin-1', 'replace').strip()
            if s: out.append(dict(text=s, x=x, y=y))
        off += size
    return out
