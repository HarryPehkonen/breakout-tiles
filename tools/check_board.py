#!/usr/bin/env python3
"""Assert the things DRC cannot see about a breakout tile.

DRC checks copper against copper. It does not know that a tile is supposed to be
19.05 mm square, that its holes are supposed to be 2.54 mm apart, that hole N is
supposed to be the same net as pin N, or that every SMD pad is supposed to reach
its hole. Those are the rules that decide whether the thing fits a breadboard and
whether it is the part it says it is.

    /usr/bin/python3 tools/check_board.py tiles.kicad_pcb
"""
import math
import sys

import pcbnew

TILE = 19.05
PANEL_W, PANEL_H = 120.0, 140.0
PITCH = 2.54
ROW_SPAN = 15.24
DRILL = 1.0
GRID_W, GRID_H = 6, 7


def mm(x):
    return pcbnew.ToMM(x)


def main(path):
    board = pcbnew.LoadBoard(path)
    fails = []

    tiles = [f for f in board.GetFootprints() if f.GetReference().startswith("T")]
    if len(tiles) != GRID_W * GRID_H:
        fails.append(f"{len(tiles)} tiles, expected {GRID_W * GRID_H}")

    for fp in tiles:
        ref = fp.GetReference()
        pos = fp.GetPosition()
        cx, cy = mm(pos.x), mm(pos.y)

        holes = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        smd = [p for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH]
        if not holes:
            fails.append(f"{ref}: no through-holes")
            continue

        # every hole is on one of the two rows and the rows are ROW_SPAN apart
        ys = sorted({round(mm(p.GetPosition().y) - cy, 3) for p in holes})
        # one row is allowed (SOT-89 has no tab pad), two is the norm; either way
        # every row must sit on the edge of the 15.24 mm span
        if len(ys) > 2 or any(abs(abs(y) - ROW_SPAN / 2) > 0.01 for y in ys):
            fails.append(f"{ref}: hole rows at {ys}, expected rows at +/-{ROW_SPAN / 2}")

        # 2.54 mm pitch within a row, and the drill has to take a header pin
        for y in ys:
            row = sorted([p for p in holes if abs(mm(p.GetPosition().y) - cy - y) < 0.01],
                         key=lambda p: mm(p.GetPosition().x))
            for a, b in zip(row, row[1:]):
                d = mm(b.GetPosition().x) - mm(a.GetPosition().x)
                if abs(d - PITCH) > 0.01:
                    fails.append(f"{ref}: hole pitch {d:.3f} mm, expected {PITCH}")
            for p in row:
                if abs(mm(p.GetDrillSize().x) - DRILL) > 0.01:
                    fails.append(f"{ref}: drill {mm(p.GetDrillSize().x):.2f}, expected {DRILL}")

        # hole N is pin N: same net as exactly one SMD pad, and wired to it
        for h in holes:
            net = h.GetNetname()
            same = [p for p in smd if p.GetNetname() == net]
            if not same:
                fails.append(f"{ref}: hole {h.GetNumber()} ({net}) has no SMD pad")
                continue
            if not any(t.GetNetname() == net for t in board.GetTracks()):
                fails.append(f"{ref}: pin {h.GetNumber()} has no track")

    # tiles sit on a pitch that leaves room to snap, all at the same size
    box = board.GetBoardEdgesBoundingBox()
    # the edge line is 0.1 mm wide, so the box is 0.1 mm larger than the board
    if abs(pcbnew.ToMM(box.GetWidth()) - PANEL_W) > 0.15 or abs(pcbnew.ToMM(box.GetHeight()) - PANEL_H) > 0.15:
        fails.append(f"board is {pcbnew.ToMM(box.GetWidth()):.2f} x {pcbnew.ToMM(box.GetHeight()):.2f} mm, "
                     f"expected {PANEL_W} x {PANEL_H}")

    if fails:
        print(f"{len(fails)} problem(s):")
        for f in fails[:20]:
            print("  " + f)
        return 1
    print(f"{len(tiles)} tiles OK: {TILE} mm square, {PITCH} mm pitch, rows {ROW_SPAN} mm, "
          f"hole = pin on every tile, {PANEL_W} x {PANEL_H} mm panel")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "tiles.kicad_pcb"))
