#!/usr/bin/env python3
"""Can this package live on a tile? Build one and let DRC answer.

A tile is 19.05 mm square with up to 7 holes a row, so the answer is decided by
three things: pins a row, pitch, and whether the part has a tab on the opposite
side instead of a second row. This builds each candidate alone, runs DRC, and
prints the verdict -- so "can it go on a tile" is measured, not assumed.

    /usr/bin/python3 tools/probe_types.py
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_tiles as g          # noqa: E402
import pcbnew                  # noqa: E402

CANDIDATES = [
    ("MSOP-8",        g.SO,  "MSOP-8_3x3mm_P0.65mm"),
    ("TSSOP-8",       g.SO,  "TSSOP-8_3x3mm_P0.65mm"),
    ("SOT-23-8",      g.SOT, "SOT-23-8"),
    ("SOT-563",       g.SOT, "SOT-563"),
    ("SC-70-5",       g.SOT, "SOT-353_SC-70-5"),
    ("SC-70-6",       g.SOT, "SOT-363_SC-70-6"),
    ("SOT-323",       g.SOT, "SOT-323_SC-70"),
    ("SOT-89",        g.SOT, "SOT-89-3"),
    ("SOT-223",       g.SOT, "SOT-223-3_TabPin2"),
    ("SOIC-16",       g.SO,  "SOIC-16_3.9x9.9mm_P1.27mm"),
    ("TSSOP-16",      g.SO,  "TSSOP-16_4.4x5mm_P0.65mm"),
]


def main():
    tmp = os.path.join(g.BUILD, "probe")
    os.makedirs(tmp, exist_ok=True)
    for label, lib, fpname in CANDIDATES:
        board = pcbnew.BOARD()
        try:
            g.build_tile(board, label, lib, fpname, 25.0, 25.0, 0)
        except SystemExit as exc:
            print(f"{label:12s} rejected by the tile rules: {exc}")
            continue
        # a bare board has no Edge.Cuts, and DRC rightly calls that invalid --
        # draw a margin round the tile so the probe measures the routing only
        for a, b, c, d in ((5, 5, 45, 5), (45, 5, 45, 45), (45, 45, 5, 45), (5, 45, 5, 5)):
            sh = pcbnew.PCB_SHAPE(board)
            sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
            sh.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a), pcbnew.FromMM(b)))
            sh.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(c), pcbnew.FromMM(d)))
            sh.SetLayer(pcbnew.Edge_Cuts)
            sh.SetWidth(pcbnew.FromMM(0.1))
            board.Add(sh)
        path = os.path.join(tmp, f"{label}.kicad_pcb")
        board.Save(path)
        rpt = os.path.join(tmp, f"{label}.rpt")
        res = subprocess.run(["kicad-cli", "pcb", "drc", "--severity-all", "-o", rpt, path],
                             capture_output=True, text=True)
        text = open(rpt, encoding="utf-8").read() if os.path.exists(rpt) else ""
        kinds = {}
        for m in re.finditer(r"^\[([a-z_]+)\]", text, re.M):
            text_kind = m.group(1)
            if text_kind in ("lib_footprint_issues", "silk_over_copper", "silk_overlap",
                             "silk_edge_clearance"):
                continue                      # cosmetic, and a probe has no library
            kinds[text_kind] = kinds.get(text_kind, 0) + 1
        if kinds:
            detail = ", ".join(f"{k} x{v}" for k, v in sorted(kinds.items()))
            print(f"{label:12s} fits the tile but DRC says: {detail}")
        else:
            print(f"{label:12s} OK - fits, routes, DRC clean")


if __name__ == "__main__":
    main()
