#!/usr/bin/python3
"""Rules for the Manhattan tiles: no holes, pads grown outward, 12 mm grid.

DRC checks copper against copper. It cannot know that this design is meant to
have no drilled holes at all, that every pad grew a wire landing, or that the
tiles are 12 mm on a 0.6 mm gap. Those are the rules that decide whether the
thing suits a knife and a glue-down build.

    /usr/bin/python3 tools/check_manhattan.py manhattan.kicad_pcb
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_manhattan as gm      # the generator owns the geometry


def mm(x):
    return pcbnew.ToMM(x)


def main(path):
    board = pcbnew.LoadBoard(path)
    fails = []

    tiles = [f for f in board.GetFootprints() if f.GetReference().startswith("M")]
    if len(tiles) != gm.COLS * gm.ROWS:
        fails.append(f"{len(tiles)} tiles, expected {gm.COLS * gm.ROWS}")

    for fp in tiles:
        ref = fp.GetReference()
        if not list(fp.Pads()):
            fails.append(f"{ref}: no pads at all")
            continue
        if any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads()):
            fails.append(f"{ref}: has a through-hole; Manhattan tiles must have none")
        c = fp.GetPosition()
        cx, cy = mm(c.x), mm(c.y)
        # every pin needs a pad of its own AND a wire pad outboard of it
        groups = {}
        for p in fp.Pads():
            q = p.GetPosition()
            groups.setdefault(p.GetNumber(), []).append(
                (mm(q.y) - cy, max(mm(p.GetSize().x), mm(p.GetSize().y))))
        for num, pads in groups.items():
            if len(pads) == 1 and pads[0][1] > 2.0:
                continue                      # a tab: it is its own landing pad
            if not any(abs(y) >= gm.TILE / 2 - 2.5 for y, _s in pads):
                fails.append(f"{ref}: pin {num} has no wire pad outside the footprint")

    # the score line has to sit in its gap, and the gap has to be wider than a
    # knife's wander
    xs = sorted({round(f.GetPosition().x / 1e6, 3) for f in tiles})
    if len(xs) > 1:
        gap = min(b - a for a, b in zip(xs, xs[1:])) - gm.TILE
        if abs(gap - gm.GAP) > 0.01:
            fails.append(f"tile gap is {gap:.2f} mm, expected {gm.GAP}")

    box = board.GetBoardEdgesBoundingBox()
    if (abs(mm(box.GetWidth()) - gm.PANEL_W) > 0.15
            or abs(mm(box.GetHeight()) - gm.PANEL_H) > 0.15):
        fails.append(f"panel is {mm(box.GetWidth()):.2f} x {mm(box.GetHeight()):.2f}, "
                     f"expected {gm.PANEL_W:.2f} x {gm.PANEL_H:.2f}")

    if fails:
        print(f"{len(fails)} problem(s):")
        for f in fails[:20]:
            print("  " + f)
        return 1
    print(f"{len(tiles)} Manhattan tiles OK: {gm.TILE} mm, no holes, "
          f"pads reach outward, {gm.GAP} mm gap, {gm.PANEL_W:.1f} x {gm.PANEL_H:.1f} mm")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "manhattan.kicad_pcb"))
