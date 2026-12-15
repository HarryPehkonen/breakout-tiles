#!/bin/sh
# Regenerate, assert the tile rules, then let DRC have the last word.
set -e
cd "$(dirname "$0")/.."

/usr/bin/python3 tools/gen_tiles.py
/usr/bin/python3 tools/check_board.py tiles.kicad_pcb

kicad-cli pcb drc --severity-all --exit-code-violations -o build/tiles-drc.rpt tiles.kicad_pcb >/dev/null 2>&1 || {
    echo "DRC failed:"; grep -E "^\[" build/tiles-drc.rpt | head -20; exit 1; }
echo "DRC: 0 violations, 0 unconnected"

kicad-cli pcb export pdf --mode-single -l F.Cu,F.SilkS,F.Mask,Edge.Cuts \
    -o build/panel.pdf tiles.kicad_pcb >/dev/null
echo "panel.pdf regenerated"
