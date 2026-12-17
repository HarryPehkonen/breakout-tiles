#!/usr/bin/env python3
"""Manhattan tiles: no holes, no header, knife-cut from a 0.4 mm sheet.

For glue-down, wire-point-to-point work on copper clad. Each SMD pad keeps its
own land pattern and grows an outward extension: that extension is the pad you
solder a 30 AWG wire to, and it is why there are no holes in the design at all.

No holes means no drilling, no plating, and nothing to catch a knife -- so the
sheet is asked for at 0.4 mm, which scores in a few passes and snaps flat. The
tiles are 12 mm square, not 19.05: nothing has to reach 0.1 in any more.

Same rule as the breadboard panel: the cuts are a silkscreen line, not a V-cut,
so the panel stays one design at the fab and is separated by hand afterwards.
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

TILE = 14.0          # 14 mm square: a 7.62 mm package span plus a wire palm either side
GAP = 0.6            # the score line runs down the middle; the break lands here
BORDER = 3.0
COLS, ROWS = 9, 10
PITCH = 1.6          # pad pitch across a row: 0.4 mm between pads at 1.2 wide
PAD_W, PAD_H = 1.2, 1.0
EXTEND = 1.6         # how far the pad grows outward for the wire
TRACK_W = 0.25
SILK_INSET = 0.6

PANEL_W = COLS * TILE + (COLS - 1) * GAP + 2 * BORDER
PANEL_H = ROWS * TILE + (ROWS - 1) * GAP + 2 * BORDER

# type, library, footprint, tiles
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
    """Pads in rows after rotation, or None. Same rule as the breadboard tile:
    a tab's lead decides the row, never the tab itself."""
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
        if pins and abs(max(abs(r[2]) for r in pins)) > TILE / 2 - 1.0:
            return None
    return rows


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

    # how wide a palm each pin can have: the row's own pitch decides, or a
    # 0.65 mm package would get pads wider than its pitch and short them all
    palm = {}
    for side, pins in rows.items():
        if len(pins) > 1:
            xs = sorted(r[1] for r in pins)
            gap = min(b - a for a, b in zip(xs, xs[1:]))
            w = min(PAD_W, max(0.35, gap - 0.25))
        else:
            w = PAD_W
        for num, _x, _y in pins:
            palm[num] = w

    # --- pads, each grown outward into its own wire landing ---------------
    for p, x, y, s in src_pads:
        npad = pcbnew.PAD(fp)
        npad.SetNumber(p.GetNumber())
        npad.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
        npad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)   # default is PTH: no drill, no barrel
        npad.SetLayerSet(p.GetLayerSet())
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            continue
        rx, ry = gt.rotate(x, y, rot)
        w, h = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
        if rot in (90, 270):
            w, h = h, w
        side = -1 if ry < 0 else 1
        big = max(w, h) > 2.0            # a tab is already a landing pad
        # the extension has to stop inside the silk frame, so a wide package
        # (SOIC-14 sits at 3.81 mm) gets a shorter one than a SOT-23-5
        room = (TILE / 2 - SILK_INSET - 0.3) - (abs(ry) + h / 2)
        ext = 0.0 if big else max(0.5, min(EXTEND, room))
        width_pad = palm.get(p.GetNumber(), PAD_W)
        size = (max(w, width_pad), h + ext)
        cy_pad = ry + side * ext / 2
        npad.SetSize(gt.v(size[0], size[1]))
        npad.SetRoundRectRadiusRatio(0.25)
        npad.SetPosition(gt.v(cx + rx, cy + cy_pad))
        fp.Add(npad)

    # --- the shell ---------------------------------------------------------
    h = TILE / 2 - SILK_INSET
    for (x1, y1, x2, y2) in ((-h, -h, h, -h), (h, -h, h, h), (h, h, -h, h), (-h, h, -h, -h)):
        gt.add_line(fp, cx, cy, x1, y1, x2, y2, pcbnew.F_SilkS)
    gt.add_text(fp, cx, cy, label, -h + 0.9, 0, 0.8, angle=90)

    # pin numbers do not fit at 12 mm with 0.65 mm pitch; the pads are in order
    # and pin 1 is marked, which is what the wiring actually needs
    gt.add_line(fp, cx, cy, -h + 0.4, -h + 0.4, -h + 1.2, -h + 0.4, pcbnew.F_SilkS, 0.3)
    gt.add_line(fp, cx, cy, -h + 0.4, -h + 0.4, -h + 0.4, -h + 1.2, pcbnew.F_SilkS, 0.3)

    board.Add(fp)

    # --- nets: each pad is its own net; the extension IS the pad ----------
    by_num = {}
    for p in fp.Pads():
        by_num.setdefault(p.GetNumber(), []).append(p)
    for num, group in by_num.items():
        net = pcbnew.NETINFO_ITEM(board, f"M{index:02d}.{num}")
        board.Add(net)
        for p in group:
            p.SetNet(net)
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

    # score lines: silk, down the middle of each gap, so a knife follows them
    top = BORDER
    bot = BORDER + ROWS * TILE + (ROWS - 1) * GAP
    left = BORDER
    right = BORDER + COLS * TILE + (COLS - 1) * GAP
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
          f"tile {TILE} mm, no holes")


if __name__ == "__main__":
    main()
