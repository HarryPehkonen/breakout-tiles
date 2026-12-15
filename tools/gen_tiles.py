#!/usr/bin/env python3
"""Generate the breakout-tile panel: SMD packages on 0.1 in pins, for a breadboard.

One panel, one tile: 15.24 x 19.05 mm, two rows of holes on 2.54 mm pitch 10.16 mm
apart (0.4 in), up to 7 pins a side. Plug header pins in and it sits in a
breadboard like a DIP.

Why a single size for everything: the panel is V-scored, and V-score needs cuts
that run edge to edge, so a grid of identical rectangles is the only layout that
gives that. One size also means one order covers every package, and snapping a
tile off is always the same motion.

The package is rotated 90 degrees, so its pad rows lie parallel to the hole rows.
That is what makes the fan-out possible on one layer: pad k and hole k share a
row, so the trace only spreads sideways and never has to cross a hole from the
other row. Rotating the other way puts the pads across the hole columns and every
trace has to squeeze between two holes -- which is a short at 0.65 mm pitch.
"""
import math
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, "build")

PITCH = 2.54
ROW_SPAN = 15.24     # 0.6 in between the two rows
TILE_W = 19.05       # 0.75 in across the rows
TILE_H = 19.05       # 0.75 in along them
DRILL = 1.0          # 0.64 mm square posts, DIP socket pins, 0.8 mm wire
PAD_D = 1.6          # 0.3 mm annular ring
TRACK_W = 0.2
PANEL = 100.0
ESCAPE = 1.2         # out of the pad row before fanning sideways
SILK_INSET = 0.6     # the V-score takes the first 0.4 mm of the tile edge

SOT = "Package_TO_SOT_SMD"
SO = "Package_SO"
DIO = "Diode_SMD"

# label, library, footprint, how many tiles
TYPES = [
    ("SOT-23-5", SOT, "SOT-23-5", 8),
    ("SOT-23-3", SOT, "SOT-23", 3),
    ("SOT-23-6", SOT, "SOT-23-6", 2),
    ("SOIC-8",   SO, "SOIC-8_3.9x4.9mm_P1.27mm", 4),
    ("TSSOP-14", SO, "TSSOP-14_4.4x5mm_P0.65mm", 5),
    ("SOIC-14",  SO, "SOIC-14_3.9x8.7mm_P1.27mm", 2),
    ("SMA",      DIO, "D_SMA", 1),
]


def mm(v):
    return pcbnew.FromMM(v)


def v(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def lib_dir(name):
    p = os.path.join("/usr/share/kicad/footprints", name + ".pretty")
    if not os.path.isdir(p):
        raise SystemExit(f"footprint library {name} not found")
    return p


def add_line(fp, cx, cy, x1, y1, x2, y2, layer, width=0.12):
    s = pcbnew.PCB_SHAPE(fp)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(v(cx + x1, cy + y1))
    s.SetEnd(v(cx + x2, cy + y2))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    fp.Add(s)


def add_text(fp, cx, cy, text, x, y, size=0.8):
    t = pcbnew.PCB_TEXT(fp)
    t.SetText(text)
    t.SetPosition(v(cx + x, cy + y))
    t.SetTextSize(v(size, size))
    t.SetTextThickness(mm(size * 0.15))
    t.SetLayer(pcbnew.F_SilkS)
    fp.Add(t)


def rotate(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def pad_layout(fp, cx, cy, rot):
    """Pads as (number, x, y) in tile-local mm, rotated into the tile frame."""
    out = []
    for p in fp.Pads():
        pos = p.GetPosition()
        x, y = pcbnew.ToMM(pos.x) - cx, pcbnew.ToMM(pos.y) - cy
        out.append((p.GetNumber(), x, y))
    return out


def rows_in_pin_order(pads):
    """Split into the two rows, ordered the way the package numbers them.

    A package rotated 90 degrees has its pins 1..n running left to right along
    one row and the rest running back along the other. If that is not what the
    footprint gives, the other rotation is the right one and the caller tries it.
    """
    top = [p for p in pads if p[2] < 0]
    bot = [p for p in pads if p[2] >= 0]
    if not top or not bot:
        return None
    top.sort(key=lambda p: p[1])
    bot.sort(key=lambda p: -p[1])
    seq = [p[0] for p in top] + [p[0] for p in bot]
    if seq != [str(i + 1) for i in range(len(pads))]:
        return None
    return top, bot


def build_tile(board, label, lib, fpname, cx, cy, index):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("Breakout", f"Tile_{label}"))
    fp.SetPosition(v(cx, cy))
    fp.SetReference(f"T{index:02d}")
    fp.SetValue(label)
    fp.Reference().SetTextSize(v(0.8, 0.8))
    fp.Value().SetTextSize(v(0.8, 0.8))

    src = pcbnew.FootprintLoad(lib_dir(lib), fpname)
    if src is None:
        raise SystemExit(f"cannot load {lib}:{fpname}")
    src_pads = []
    for p in src.Pads():
        pos = p.GetPosition()
        s = p.GetSize()
        src_pads.append((p, pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), s))

    # --- rotate so the pad rows lie parallel to the hole rows --------------
    # Hole k sits at the same ordinal place in its row as pad k, so the trace
    # from a pad to its hole is nearly vertical: it cannot cross another one,
    # whatever the package's pitch. Silk prints every number, so the row order
    # is read off the board rather than assumed to be DIP's.
    rot = 90
    uniq, seen = [], set()
    for p, x, y, _s in src_pads:
        if p.GetNumber() in seen:
            continue
        seen.add(p.GetNumber())
        rx, ry = rotate(x, y, rot)
        uniq.append((p.GetNumber(), rx, ry))
    top = sorted([p for p in uniq if p[2] < 0], key=lambda p: p[1])
    bot = sorted([p for p in uniq if p[2] >= 0], key=lambda p: p[1])
    if not top or not bot:
        raise SystemExit(f"{label}: pads do not fall into two rows")
    if len(top) > 7 or len(bot) > 7:
        raise SystemExit(f"{label}: {len(top)}+{len(bot)} pins will not fit 7 a row")


    for p, x, y, _s in src_pads:
        npad = pcbnew.PAD(fp)
        npad.SetNumber(p.GetNumber())
        npad.SetShape(p.GetShape())
        npad.SetSize(p.GetSize())
        npad.SetAttribute(p.GetAttribute())
        npad.SetLayerSet(p.GetLayerSet())
        if p.GetShape() == pcbnew.PAD_SHAPE_ROUNDRECT:
            npad.SetRoundRectRadiusRatio(p.GetRoundRectRadiusRatio())
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            npad.SetDrillSize(p.GetDrillSize())
        rx, ry = rotate(x, y, rot)
        npad.SetPosition(v(cx + rx, cy + ry))
        if rot:
            npad.SetOrientationDegrees(p.GetOrientationDegrees() + rot)
        fp.Add(npad)

    # --- the shell ---------------------------------------------------------
    hw, hh = TILE_W / 2 - SILK_INSET, TILE_H / 2 - SILK_INSET
    for (x1, y1, x2, y2) in ((-hw, -hh, hw, -hh), (hw, -hh, hw, hh),
                             (hw, hh, -hw, hh), (-hw, hh, -hw, -hh)):
        add_line(fp, cx, cy, x1, y1, x2, y2, pcbnew.F_SilkS)
    add_text(fp, cx, cy, label, 0, -4.7, 0.9)
    fp.Reference().SetVisible(False)

    # --- holes: in the same row as their pin, spread out to 0.1 in ----------
    holes = {}
    for i, (num, _x, _y) in enumerate(top):
        holes[num] = (-PITCH * (len(top) - 1) / 2 + PITCH * i, -ROW_SPAN / 2)
    for i, (num, _x, _y) in enumerate(bot):
        holes[num] = (-PITCH * (len(bot) - 1) / 2 + PITCH * i, ROW_SPAN / 2)

    nets = {}
    for num in holes:
        net = pcbnew.NETINFO_ITEM(board, f"T{index:02d}.{num}")
        board.Add(net)
        nets[num] = net

    for num, (hx, hy) in holes.items():
        hpad = pcbnew.PAD(fp)
        hpad.SetNumber(str(num))
        hpad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        hpad.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        hpad.SetSize(v(PAD_D, PAD_D))
        hpad.SetDrillSize(v(DRILL, DRILL))
        hpad.SetLayerSet(hpad.PTHMask())
        hpad.SetPosition(v(cx + hx, cy + hy))
        hpad.SetNet(nets[num])
        fp.Add(hpad)
        add_text(fp, cx, cy, str(num), hx, hy + (1.6 if hy < 0 else -1.6), 0.8)

    board.Add(fp)

    # --- the fan-out: same row, so it only spreads sideways -----------------
    by_num = {}
    for p in fp.Pads():
        by_num.setdefault(p.GetNumber(), []).append(p)
    for num, (hx, hy) in holes.items():
        net = nets[num]
        for p in by_num[str(num)]:
            p.SetNet(net)
        side = -1 if hy < 0 else 1
        for p in by_num[str(num)]:
            pos = p.GetPosition()
            px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            if abs(px - (cx + hx)) < 1e-3 and abs(py - (cy + hy)) < 1e-3:
                continue          # the hole itself, already this net's endpoint
            # out of the pad row first: a 1.4 mm long pad at 0.65 mm pitch is
            # cornered by a trace that starts fanning immediately
            _track(board, net, px, py, px, py + side * ESCAPE)
            _track(board, net, px, py + side * ESCAPE, cx + hx, cy + hy)
    return fp


def _track(board, net, x1, y1, x2, y2):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(v(x1, y1))
    t.SetEnd(v(x2, y2))
    t.SetWidth(mm(TRACK_W))
    t.SetLayer(pcbnew.F_Cu)
    t.SetNet(net)
    board.Add(t)


def main():
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(ROOT, "tiles.kicad_pcb")
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)

    cols = int(PANEL // TILE_W)
    rows = int(PANEL // TILE_H)
    slots = [(c, r) for r in range(rows) for c in range(cols)]
    order = []
    for label, lib, fpname, count in TYPES:
        order += [label] * count
    if len(order) > len(slots):
        raise SystemExit(f"{len(order)} tiles will not fit {len(slots)} slots")
    order += [TYPES[0][0]] * (len(slots) - len(order))
    spec = {t[0]: t for t in TYPES}

    x0 = (PANEL - cols * TILE_W) / 2 + TILE_W / 2
    y0 = (PANEL - rows * TILE_H) / 2 + TILE_H / 2
    for i, (label, (c, r)) in enumerate(zip(order, slots)):
        _, lib, fpname, _n = spec[label]
        build_tile(board, label, lib, fpname, x0 + c * TILE_W, y0 + r * TILE_H, i)

    for (a, b, c, d) in ((0, 0, PANEL, 0), (PANEL, 0, PANEL, PANEL),
                         (PANEL, PANEL, 0, PANEL), (0, PANEL, 0, 0)):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(v(a, b))
        s.SetEnd(v(c, d))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)

    # V-score: on Dwgs.User, which is how the fab is told to cut rather than
    # rout. The panel outline stays the only thing on Edge.Cuts.
    for k in range(cols + 1):
        x = x0 - TILE_W / 2 + k * TILE_W
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(v(x, 0))
        s.SetEnd(v(x, PANEL))
        s.SetLayer(pcbnew.Dwgs_User)
        s.SetWidth(mm(0.1))
        board.Add(s)
    for k in range(rows + 1):
        y = y0 - TILE_H / 2 + k * TILE_H
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(v(0, y))
        s.SetEnd(v(PANEL, y))
        s.SetLayer(pcbnew.Dwgs_User)
        s.SetWidth(mm(0.1))
        board.Add(s)

    libdir = os.path.join(ROOT, "Breakout.pretty")
    os.makedirs(libdir, exist_ok=True)
    seen = set()
    for fp in board.GetFootprints():
        name = str(fp.GetFPID().GetLibItemName())
        if name in seen:
            continue
        seen.add(name)
        pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(libdir, fp)
    with open(os.path.join(ROOT, "fp-lib-table"), "w", encoding="utf-8") as fh:
        fh.write('(fp_lib_table\n  (lib (name "Breakout")(type "KiCad")'
                 '(uri "${KIPRJMOD}/Breakout.pretty")(options "")'
                 '(descr "SMD breakout tiles"))\n)\n')

    board.Save(out)
    print(f"{out}: {len(order)} tiles ({cols}x{rows} grid), "
          f"tile {TILE_W} x {TILE_H} mm, rows {ROW_SPAN} mm")


if __name__ == "__main__":
    main()
