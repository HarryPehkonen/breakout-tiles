#!/usr/bin/env python3
"""Manhattan tiles: separate wire pads outside the footprint, no holes, 0.4 mm.

For glue-down point-to-point work on copper clad. The part keeps its own land
pattern exactly as the library draws it, and every pin gets a second, larger pad
outboard of it -- that outer pad is where the wire goes. A short trace joins the
two. Nothing is grown, nothing is shared: you can see the wire pad and the part's
pad as two separate things, which is the point.

No plated holes anywhere, so a knife can separate the sheet at 0.4 mm without
catching an edge. The tiles sit 0.2 mm apart with one silkscreen line down the
middle of that gap: score on the line, snap, and the ragged break lands in
material that belongs to neither tile.
"""
import copy
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_tiles as gt          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(ROOT, "build")

TILE = 18.0          # 18 mm: 7 wire pads on 2.54 mm pitch is 15.24 mm of span
GAP = 0.2            # the knife scores down the middle of this
BORDER = 3.0
COLS, ROWS = 8, 8
F_PAD = pcbnew.LSET()
for _l in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask):
    F_PAD.AddLayer(_l)

WIRE_D = 1.6                   # the wire pad: same size as the DIP tile's ring
WIRE_PITCH = 2.54              # and the same 0.1 in spacing -- that is the point
CUT_MARGIN = 0.5               # bare laminate between the outer copper and the knife
PALM_REACH = 0.9               # gap between the part's pad and its wire pad
TRACK_W = 0.15
ESCAPE = 1.0                   # straight out of the pad row before fanning
SILK_INSET = 0.5   # unused now that the frame is gone; kept for the label

PANEL_W = COLS * TILE + (COLS - 1) * GAP + 2 * BORDER
PANEL_H = ROWS * TILE + (ROWS - 1) * GAP + 2 * BORDER

TYPES = [
    ("SOT-23-6", gt.SOT, "SOT-23-6", 14),
    ("SC-70-6",  gt.SOT, "SOT-363_SC-70-6", 10),
    ("SOIC-8",   gt.SO, "SOIC-8_3.9x4.9mm_P1.27mm", 8),
    ("TSSOP-14", gt.SO, "TSSOP-14_4.4x5mm_P0.65mm", 10),
    ("SOIC-14",  gt.SO, "SOIC-14_3.9x8.7mm_P1.27mm", 6),
    ("MSOP-8",   gt.SO, "MSOP-8_3x3mm_P0.65mm", 5),
    ("TSSOP-8",  gt.SO, "TSSOP-8_3x3mm_P0.65mm", 4),
    ("SMA",      gt.DIO, "D_SMA", 3),
    ("SOD-323",  gt.DIO, "D_SOD-323", 2),
    ("SOD-523",  gt.DIO, "D_SOD-523", 2),
]

# printed on the BACK, so the top carries only pin numbers: what seats here,
# and where the number that shifts actually goes
COMPAT = {
    "SOT-23-6": ("SOT-23-3/-5/-6", "5p:5=6  3p:3=5"),
    "SC-70-6":  ("SC-70-5/-6/SOT-323", "5p:5=6  3p:3=5"),
}


def pad_rows(src_pads, rot):
    """Pads in rows after rotation, or None. A tab's lead decides the row."""
    per = {}
    for p, x, y, s in src_pads:
        num = p.GetNumber()
        if not num:
            continue
        rx, ry = gt.rotate(x, y, rot)
        per.setdefault(num, []).append((rx, ry, s.x * s.y))
    rows = {-1: [], 1: []}
    for num, entries in per.items():
        rx, ry, _a = min(entries, key=lambda e: e[2])
        rows[1 if ry >= 0 else -1].append((num, rx, ry))
    if not rows[-1] and not rows[1]:
        return None
    if len(rows[-1]) > 7 or len(rows[1]) > 7:
        return None
    for side, pins in rows.items():
        if pins and max(abs(r[2]) for r in pins) > TILE / 2 - 3.0:
            return None
    return rows


def wire_positions(n):
    """Wire pads on 0.1 in pitch, centred -- the same rows the DIP tile had."""
    return [-WIRE_PITCH * (n - 1) / 2 + WIRE_PITCH * i for i in range(n)]


def build_tile(board, label, lib, fpname, cx, cy, index):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("Manhattan", f"MTile_{label}"))
    fp.SetReference(f"M{index:02d}")
    fp.SetValue(label)
    fp.Reference().SetVisible(False)

    src = pcbnew.FootprintLoad(gt.lib_dir(lib), fpname)
    if src is None:
        raise SystemExit(f"cannot load {lib}:{fpname}")
    for model in src.Models():
        fp.Add3DModel(copy.copy(model))

    src_pads = []
    for p in src.Pads():
        pos = p.GetPosition()
        src_pads.append((p, pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), p.GetSize()))

    chosen = None
    for rot in (90, 270, 0, 180):
        rows = pad_rows(src_pads, rot)
        if rows:
            chosen = (rot, rows)
            break
    if not chosen:
        raise SystemExit(f"{label}: no rotation fits a {TILE} mm tile")
    rot, rows = chosen

    # --- the part's own pads, exactly as the library draws them -----------
    for p, x, y, s in src_pads:
        npad = pcbnew.PAD(fp)
        npad.SetNumber(p.GetNumber())
        npad.SetShape(p.GetShape())
        npad.SetSize(p.GetSize())
        npad.SetAttribute(p.GetAttribute())
        npad.SetLayerSet(p.GetLayerSet())
        if p.GetShape() == pcbnew.PAD_SHAPE_ROUNDRECT:
            npad.SetRoundRectRadiusRatio(p.GetRoundRectRadiusRatio())
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            continue                       # no holes anywhere in this design
        rx, ry = gt.rotate(x, y, rot)
        npad.SetPosition(gt.v(rx, ry))
        if rot:
            npad.SetOrientationDegrees(p.GetOrientationDegrees() + rot)
        fp.Add(npad)

    part_xy = {}
    for p in fp.Pads():
        q = p.GetPosition()
        part_xy.setdefault(p.GetNumber(), []).append(
            (pcbnew.ToMM(q.x), pcbnew.ToMM(q.y)))

    # --- the wire pads, outboard, one per pin ------------------------------
    palms = []
    for side, pins in rows.items():
        pins = sorted(pins, key=lambda r: r[1])
        xs = wire_positions(len(pins))
        for i, (num, _padx, _ry) in enumerate(pins):
            px = xs[i]
            palm = pcbnew.PAD(fp)
            palm.SetNumber(str(num))
            palm.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
            palm.SetSize(gt.v(WIRE_D, WIRE_D))
            palm.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            palm.SetLayerSet(F_PAD)
            py = side * (TILE / 2 - CUT_MARGIN - WIRE_D / 2)
            palm.SetPosition(gt.v(px, py))
            fp.Add(palm)
            gt.add_text(fp, 0, 0, str(num), px, py + (1.75 if py < 0 else -1.75), 0.8)
            palms.append((num, px, py, list(part_xy[str(num)])))

    # --- the shell ---------------------------------------------------------
    h = TILE / 2 - SILK_INSET
    gt.add_text(fp, 0, 0, label, -h, 0, 0.8, angle=90)
    if label in COMPAT:
        one, two = COMPAT[label]
        gt.add_text(fp, 0, 0, one, 0, h - 2.4, 0.8, layer=pcbnew.B_SilkS, mirror=True)
        gt.add_text(fp, 0, 0, two, 0, h - 0.5, 0.8, layer=pcbnew.B_SilkS, mirror=True)
    # the pin numbers identify the pins now, so the corner marker is gone:
    # in the corner it sat on the outermost wire pad's mask

    fp.SetPosition(gt.v(cx, cy))
    board.Add(fp)

    # --- nets, and the trace from each part pad to its wire pad ------------
    by_num = {}
    for p in fp.Pads():
        by_num.setdefault(p.GetNumber(), []).append(p)
    nets = {}
    for num, group in by_num.items():
        net = pcbnew.NETINFO_ITEM(board, f"M{index:02d}.{num}")
        board.Add(net)
        nets[num] = net
        for p in group:
            p.SetNet(net)

    for num, px, py, part_pads in palms:
        net = nets[num]
        for (rx, ry) in part_pads:
            side = -1 if ry < 0 else 1
            # straight out of the pad row first: at 0.65 pitch a trace that
            # angles immediately corners its neighbour's escape
            gt._track(board, net, cx + rx, cy + ry, cx + rx, cy + ry + side * ESCAPE)
            gt._track(board, net, cx + rx, cy + ry + side * ESCAPE, cx + px, cy + py)
    return fp


def main():
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(ROOT, "manhattan.kicad_pcb")
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)

    slots = [(c, r) for r in range(ROWS) for c in range(COLS)]
    order = []
    for label, lib, fpname, count in TYPES:
        order += [label] * count
    if len(order) > len(slots):
        raise SystemExit(f"{len(order)} tiles will not fit {len(slots)} slots")
    order += [TYPES[0][0]] * (len(slots) - len(order))
    spec = {t[0]: t for t in TYPES}

    step = TILE + GAP
    for i, (label, (c, r)) in enumerate(zip(order, slots)):
        _, lib, fpname, _n = spec[label]
        build_tile(board, label, lib, fpname,
                   BORDER + TILE / 2 + c * step, BORDER + TILE / 2 + r * step, i)

    for (a, b, c, d) in ((0, 0, PANEL_W, 0), (PANEL_W, 0, PANEL_W, PANEL_H),
                         (PANEL_W, PANEL_H, 0, PANEL_H), (0, PANEL_H, 0, 0)):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(gt.v(a, b))
        s.SetEnd(gt.v(c, d))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(gt.mm(0.1))
        board.Add(s)

    # one line per gap, dead centre: the knife goes there
    top, bot = BORDER, BORDER + ROWS * TILE + (ROWS - 1) * GAP
    left, right = BORDER, BORDER + COLS * TILE + (COLS - 1) * GAP
    for k in range(1, COLS):
        x = BORDER + k * TILE + (k - 0.5) * GAP
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(gt.v(x, top))
        s.SetEnd(gt.v(x, bot))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(gt.mm(0.12))
        board.Add(s)
    for k in range(1, ROWS):
        y = BORDER + k * TILE + (k - 0.5) * GAP
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(gt.v(left, y))
        s.SetEnd(gt.v(right, y))
        s.SetLayer(pcbnew.F_SilkS)
        s.SetWidth(gt.mm(0.12))
        board.Add(s)

    libdir = os.path.join(ROOT, "Manhattan.pretty")
    os.makedirs(libdir, exist_ok=True)
    seen = set()
    for fp in board.GetFootprints():
        name = str(fp.GetFPID().GetLibItemName())
        if name in seen:
            continue
        seen.add(name)
        pcbnew.PCB_IO_KICAD_SEXPR().FootprintSave(libdir, fp)
    gt.write_lib_table()

    board.Save(out)
    print(f"{out}: {len(order)} tiles ({COLS}x{ROWS}, {PANEL_W:.1f} x {PANEL_H:.1f} mm), "
          f"tile {TILE} mm, gap {GAP} mm, no holes")


if __name__ == "__main__":
    main()
