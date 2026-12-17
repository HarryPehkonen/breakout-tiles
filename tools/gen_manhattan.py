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

TILE = 14.0          # 14 mm: a 7.62 mm package span plus a wire-pad row each side
GAP = 0.2            # the knife scores down the middle of this
BORDER = 3.0
COLS, ROWS = 9, 10
F_PAD = pcbnew.LSET()
for _l in (pcbnew.F_Cu, pcbnew.F_Paste, pcbnew.F_Mask):
    F_PAD.AddLayer(_l)

PALM_W, PALM_H = 0.8, 1.6      # a tall narrow palm: wire lands on it, pitch stays tight
PALM_REACH = 0.9               # gap between the part's pad and its wire pad
TRACK_W = 0.15
ESCAPE = 0.9                   # straight out of the pad row before fanning
SILK_INSET = 0.5

PANEL_W = COLS * TILE + (COLS - 1) * GAP + 2 * BORDER
PANEL_H = ROWS * TILE + (ROWS - 1) * GAP + 2 * BORDER

TYPES = [
    ("SOT-23-5", gt.SOT, "SOT-23-5", 12),
    ("SOT-23-3", gt.SOT, "SOT-23", 8),
    ("SOT-23-6", gt.SOT, "SOT-23-6", 6),
    ("TSSOP-14", gt.SO, "TSSOP-14_4.4x5mm_P0.65mm", 12),
    ("SOIC-8",   gt.SO, "SOIC-8_3.9x4.9mm_P1.27mm", 8),
    ("SOIC-14",  gt.SO, "SOIC-14_3.9x8.7mm_P1.27mm", 6),
    ("MSOP-8",   gt.SO, "MSOP-8_3x3mm_P0.65mm", 6),
    ("TSSOP-8",  gt.SO, "TSSOP-8_3x3mm_P0.65mm", 5),
    ("SC-70-5",  gt.SOT, "SOT-353_SC-70-5", 5),
    ("SC-70-6",  gt.SOT, "SOT-363_SC-70-6", 5),
    ("SOT-323",  gt.SOT, "SOT-323_SC-70", 5),
    ("SOD-323",  gt.DIO, "D_SOD-323", 5),
    ("SOD-523",  gt.DIO, "D_SOD-523", 3),
    ("SMA",      gt.DIO, "D_SMA", 4),
]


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


def row_pitch(pins):
    """The pitch the part's own pads sit at in this row."""
    if len(pins) < 2:
        return 0.0
    xs = sorted(r[1] for r in pins)
    return min(b - a for a, b in zip(xs, xs[1:]))


def build_tile(board, label, lib, fpname, cx, cy, index):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("Manhattan", f"MTile_{label}"))
    fp.SetPosition(gt.v(cx, cy))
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
        npad.SetPosition(gt.v(cx + rx, cy + ry))
        if rot:
            npad.SetOrientationDegrees(p.GetOrientationDegrees() + rot)
        fp.Add(npad)

    part_xy = {}
    for p in fp.Pads():
        q = p.GetPosition()
        part_xy.setdefault(p.GetNumber(), []).append(
            (pcbnew.ToMM(q.x) - cx, pcbnew.ToMM(q.y) - cy))

    # --- the wire pads, outboard, one per pin ------------------------------
    palms = []
    for side, pins in rows.items():
        pins = sorted(pins, key=lambda r: r[1])
        pitch = row_pitch(pins)
        palm_w = max(0.4, min(PALM_W, pitch - 0.25)) if pitch else PALM_W
        for i, (num, px, ry) in enumerate(pins):
            palm = pcbnew.PAD(fp)
            palm.SetNumber(str(num))
            palm.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
            palm.SetSize(gt.v(palm_w, PALM_H))
            palm.SetRoundRectRadiusRatio(0.25)
            palm.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            palm.SetLayerSet(F_PAD)
            # two staggered lanes: the neighbour of a wire pad is a lane away,
            # which is what lets a 0.65 mm fan reach 1.6 mm pads without the
            # trace grazing the pad next door
            py = side * (TILE / 2 - SILK_INSET - 0.35 - PALM_H / 2)
            palm.SetPosition(gt.v(cx + px, cy + py))
            fp.Add(palm)
            palms.append((num, px, py, list(part_xy[str(num)])))

    # --- the shell ---------------------------------------------------------
    h = TILE / 2 - SILK_INSET
    for (x1, y1, x2, y2) in ((-h, -h, h, -h), (h, -h, h, h), (h, h, -h, h), (-h, h, -h, -h)):
        gt.add_line(fp, cx, cy, x1, y1, x2, y2, pcbnew.F_SilkS)
    gt.add_text(fp, cx, cy, label, -h + 0.9, 0, 0.8, angle=90)
    gt.add_line(fp, cx, cy, -h + 0.4, -h + 0.4, -h + 1.2, -h + 0.4, pcbnew.F_SilkS, 0.3)
    gt.add_line(fp, cx, cy, -h + 0.4, -h + 0.4, -h + 0.4, -h + 1.2, pcbnew.F_SilkS, 0.3)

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

    board.Save(out)
    print(f"{out}: {len(order)} tiles ({COLS}x{ROWS}, {PANEL_W:.1f} x {PANEL_H:.1f} mm), "
          f"tile {TILE} mm, gap {GAP} mm, no holes")


if __name__ == "__main__":
    main()
