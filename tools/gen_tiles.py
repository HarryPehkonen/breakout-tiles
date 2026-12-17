#!/usr/bin/env python3
"""Generate the breadboard breakout panel: SMD packages on 0.1 in pins.

One tile size, 19.05 mm square, V-scored on a 100 x 150 mm panel. Each tile
carries one SMD package and brings its pins out to plated holes on 2.54 mm pitch,
15.24 mm apart, so header pins soldered in make it a breadboard part.

Why one size for everything: the panel is V-scored, and V-score needs a cut that
runs edge to edge, so a grid of identical squares is the only layout that allows
it. It also means one order covers every package.

Why the holes are at the tile's ends: the fan-out from a 0.65 mm pitch package
to 2.54 mm holes needs about 5 mm of run. Put a hole column along the tile's
sides and every trace has to squeeze between two holes -- that is a short at
every pin. At the ends, each trace has the length of the tile to spread out in.

Why the package is rotated: the generator tries rotations until the pads fall
into one or two rows, then puts the holes in those same rows. Pad k and hole k
share a row, so the trace only spreads sideways and cannot cross another.
"""
import copy
import math
import os

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, "build")

PITCH = 2.54
ROW_SPAN = 15.24     # 0.6 in between the hole rows
TILE = 19.05         # 0.75 in square
DRILL = 1.0          # 0.64 mm square posts, DIP socket pins, 0.8 mm wire
PAD_D = 1.6          # 0.3 mm annular ring
TRACK_W = 0.2
ESCAPE = 1.2         # straight out of the pad row before fanning sideways
COLS, ROWS = 6, 7
GAP = 2.5            # bare laminate between tiles: the saw's kerf lands here
BORDER = 3.0
PANEL_W = COLS * TILE + (COLS - 1) * GAP + 2 * BORDER
PANEL_H = ROWS * TILE + (ROWS - 1) * GAP + 2 * BORDER
SILK_INSET = 0.6     # the V-score takes the first 0.4 mm of the tile edge

SOT = "Package_TO_SOT_SMD"
SO = "Package_SO"
DIO = "Diode_SMD"

# label, library, footprint, tiles
TYPES = [
    ("SOT-23-5", SOT, "SOT-23-5", 7),
    ("TSSOP-14", SO, "TSSOP-14_4.4x5mm_P0.65mm", 4),
    ("SOIC-8",   SO, "SOIC-8_3.9x4.9mm_P1.27mm", 3),
    ("SOT-23-3", SOT, "SOT-23", 2),
    ("SOT-23-6", SOT, "SOT-23-6", 1),
    ("SOIC-14",  SO, "SOIC-14_3.9x8.7mm_P1.27mm", 2),
    ("SMA",      DIO, "D_SMA", 2),
    # the small-pitch and odd-shape families, two each so a new chip is already
    # in the drawer instead of a second order
    ("MSOP-8",   SO, "MSOP-8_3x3mm_P0.65mm", 2),
    ("TSSOP-8",  SO, "TSSOP-8_3x3mm_P0.65mm", 2),
    ("SC-70-5",  SOT, "SOT-353_SC-70-5", 2),
    ("SC-70-6",  SOT, "SOT-363_SC-70-6", 2),
    ("SOT-323",  SOT, "SOT-323_SC-70", 2),
    ("SOT-223",  SOT, "SOT-223-3_TabPin2", 2),   # regulator with a tab
    ("SOT-89",   SOT, "SOT-89-3", 2),            # single row, tab is not a pad
    ("SOD-323",  DIO, "D_SOD-323", 2),           # CUS10S30 rectifiers
    ("SOD-523",  DIO, "D_SOD-523", 2),           # 1N914BWT small-signal
    ("DPAK",     SOT, "TO-252-3_TabPin2", 2),    # LM317M, tab is pin 2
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


def add_text(fp, cx, cy, text, x, y, size=0.8, angle=0, layer=None, mirror=False):
    t = pcbnew.PCB_TEXT(fp)
    t.SetText(text)
    if angle:
        t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
    t.SetPosition(v(cx + x, cy + y))
    t.SetTextSize(v(size, size))
    t.SetTextThickness(mm(size * 0.15))
    t.SetLayer(pcbnew.F_SilkS if layer is None else layer)
    if mirror:
        t.SetMirrored(True)
    fp.Add(t)


def rotate(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def unique_pads(src_pads):
    """One pad per pin number: a tab shares its pin's number, and it is not a row."""
    seen, out = set(), []
    for p, x, y, _s in src_pads:
        if not p.GetNumber():
            continue                  # a paste-only aperture, not a pin
        if p.GetNumber() in seen:
            continue
        seen.add(p.GetNumber())
        out.append((p.GetNumber(), x, y))
    return out


def place_holes(src_pads, rot):
    """One hole per pin, on the side where that pin's smallest pad sits.

    A tab package has two pads on one pin: the lead and the tab, which is the big
    one. The lead decides the row, because the tab would put the pin under the
    part's own body and drag every neighbouring trace across it. The tab is then
    wired to that pin's hole with a trace of its own.

    Returns None if this rotation is no good, so the caller can try another.
    """
    per = {}
    for p, x, y, s in src_pads:
        num = p.GetNumber()
        if not num:
            continue                      # a paste-only aperture, not a pin
        rx, ry = rotate(x, y, rot)
        per.setdefault(num, []).append((rx, ry, s.x * s.y))

    rows = {-1: [], 1: []}
    for num, entries in per.items():
        rx, ry, _area = min(entries, key=lambda e: e[2])
        rows[1 if ry >= 0 else -1].append((num, rx))

    holes = {}
    for side in (-1, 1):
        pins = sorted(rows[side], key=lambda e: e[1])
        if not pins:
            continue
        if len(pins) > 7:
            return None
        for i, (num, _x) in enumerate(pins):
            holes[num] = (-PITCH * (len(pins) - 1) / 2 + PITCH * i, side * ROW_SPAN / 2)
    return holes or None


def build_tile(board, label, lib, fpname, cx, cy, index):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("Breakout", f"Tile_{label}"))
    fp.SetPosition(v(cx, cy))
    fp.SetReference(f"T{index:02d}")
    fp.SetValue(label)
    fp.Reference().SetTextSize(v(0.8, 0.8))
    fp.Reference().SetVisible(False)
    fp.Value().SetTextSize(v(0.8, 0.8))

    src = pcbnew.FootprintLoad(lib_dir(lib), fpname)
    if src is None:
        raise SystemExit(f"cannot load {lib}:{fpname}")
    src_pads = []
    for p in src.Pads():
        pos = p.GetPosition()
        src_pads.append((p, pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), p.GetSize()))

    # carry the library's 3D model across, or the board opens as a bare panel
    for model in src.Models():
        fp.Add3DModel(copy.copy(model))

    chosen = None
    for rot in (90, 270, 0, 180):
        holes = place_holes(src_pads, rot)
        if holes:
            chosen = (rot, holes)
            break
    if not chosen:
        raise SystemExit(f"{label}: no rotation puts the pads into rows of at most 7")
    rot, holes = chosen

    pmax = 0.0
    for p, x, y, _s in src_pads:
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
            rx, ry = rotate(x, y, rot)
            pmax = max(pmax, abs(ry) + pcbnew.ToMM(_s.y) / 2)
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
    hw = hh = TILE / 2 - SILK_INSET
    for (x1, y1, x2, y2) in ((-hw, -hh, hw, -hh), (hw, -hh, hw, hh),
                             (hw, hh, -hw, hh), (-hw, hh, -hw, -hh)):
        add_line(fp, cx, cy, x1, y1, x2, y2, pcbnew.F_SilkS)
    label_y = -4.7 if pmax < 3.5 else -(pmax + 1.0)
    add_text(fp, cx, cy, label, 0, label_y, 0.9)
    n_top = sum(1 for _n, (_x, y) in holes.items() if y < 0)
    n_bot = len(holes) - n_top
    if pmax < 3.5:                      # only where the part leaves the room
        add_text(fp, cx, cy, f"{n_top}+{n_bot}" if n_bot else f"{n_top}", 0, 4.7, 0.8)

    # --- the holes (placement already decided above) -----------------------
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
        # inboard of the hole when the part is far enough away for the glyph to
        # sit in that gap; otherwise beside the hole, in its own row. A tab part
        # reaches within a millimetre of the hole row, and a two-digit label
        # between two holes at 2.54 pitch does not fit.
        if pmax + 1.2 < ROW_SPAN / 2 - 0.8:
            add_text(fp, cx, cy, str(num), hx, hy + (1.5 if hy < 0 else -1.5), 0.8)
        else:
            # A tab package leaves 0.7 mm between its leads and the hole row, and
            # the frame sits 0.5 mm outside the holes: there is nowhere to print a
            # number that is not on a pad or off the tile. The holes sit directly
            # over their own leads, in order, so the tile reads without them.
            pass

    board.Add(fp)

    # --- the fan-out -------------------------------------------------------
    by_num = {}
    for p in fp.Pads():
        by_num.setdefault(p.GetNumber(), []).append(p)
    for num, (hx, hy) in holes.items():
        net = nets[num]
        side = -1 if hy < 0 else 1
        for p in by_num[str(num)]:
            p.SetNet(net)
        for p in by_num[str(num)]:
            pos = p.GetPosition()
            px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            if abs(px - (cx + hx)) < 1e-3 and abs(py - (cy + hy)) < 1e-3:
                continue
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


def write_lib_table():
    """Both libraries, whichever generator runs: they share one table, and a
    generator that writes only its own entry deletes the other one."""
    entries = [("Breakout", "Breakout.pretty", "SMD breakout tiles"),
               ("Manhattan", "Manhattan.pretty", "Manhattan tiles")]
    body = "".join(
        f'  (lib (name "{n}")(type "KiCad")(uri "${{KIPRJMOD}}/{d}")(options "")'
        f'(descr "{c}"))\n' for n, d, c in entries)
    with open(os.path.join(ROOT, "fp-lib-table"), "w", encoding="utf-8") as fh:
        fh.write("(fp_lib_table\n" + body + ")\n")


def main():
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(ROOT, "tiles.kicad_pcb")
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)

    cols, rows = COLS, ROWS
    slots = [(c, r) for r in range(rows) for c in range(cols)]
    order = []
    for label, lib, fpname, count in TYPES:
        order += [label] * count
    if len(order) > len(slots):
        raise SystemExit(f"{len(order)} tiles will not fit {len(slots)} slots")
    order += [TYPES[0][0]] * (len(slots) - len(order))
    spec = {t[0]: t for t in TYPES}

    step = TILE + GAP
    x0 = BORDER + TILE / 2
    y0 = BORDER + TILE / 2
    for i, (label, (c, r)) in enumerate(zip(order, slots)):
        _, lib, fpname, _n = spec[label]
        build_tile(board, label, lib, fpname, x0 + c * step, y0 + r * step, i)

    for (a, b, c, d) in ((0, 0, PANEL_W, 0), (PANEL_W, 0, PANEL_W, PANEL_H),
                         (PANEL_W, PANEL_H, 0, PANEL_H), (0, PANEL_H, 0, 0)):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(v(a, b))
        s.SetEnd(v(c, d))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        board.Add(s)

    # The cuts are SILKSCREEN guides, not geometry. JLCPCB charges per design the
    # moment the artwork is separable -- v-cut, milling or slots -- and their own
    # guidance for a prototype is one rectangle with no separation at all. The
    # 2.5 mm gap between tiles is bare laminate: a 2.4 mm thin-kerf blade down the
    # middle of it never touches a pad, which is what makes a table saw usable.
    sil_top = BORDER
    sil_bot = BORDER + rows * TILE + (rows - 1) * GAP
    sil_left = BORDER
    sil_right = BORDER + cols * TILE + (cols - 1) * GAP
    for k in range(1, cols):
        x = BORDER + k * TILE + (k - 0.5) * GAP
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(v(x, sil_top))
        s.SetEnd(v(x, sil_bot))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(mm(0.15))
        board.Add(s)
    for k in range(1, rows):
        y = BORDER + k * TILE + (k - 0.5) * GAP
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(v(sil_left, y))
        s.SetEnd(v(sil_right, y))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(mm(0.15))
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
    write_lib_table()

    board.Save(out)
    print(f"{out}: {len(order)} tiles ({cols}x{rows} grid, {PANEL_W} x {PANEL_H} mm), "
          f"tile {TILE} mm, rows {ROW_SPAN} mm")


if __name__ == "__main__":
    main()
