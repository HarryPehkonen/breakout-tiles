#!/bin/sh
# The fab archive: what goes to JLCPCB, generated from the committed board.
set -e
cd "$(dirname "$0")/.."

rm -rf build/fab
mkdir -p build/fab

# copper, mask, silk, outline, and the V-score lines (on Dwgs.User, never on
# Edge.Cuts -- a line on the outline layer would be routed as a slot)
kicad-cli pcb export gerbers --no-x2 --subtract-soldermask \
    -l F.Cu,B.Cu,F.Paste,F.SilkS,F.Mask,Edge.Cuts,Dwgs.User \
    -o build/fab tiles.kicad_pcb

kicad-cli pcb export drill --format excellon --drill-origin absolute \
    --generate-map -o build/fab tiles.kicad_pcb

# a drawing that shows the score lines, for the order notes
kicad-cli pcb export pdf --mode-single -l F.Cu,Dwgs.User,Edge.Cuts \
    -o build/fab/panel-vcut-drawing.pdf tiles.kicad_pcb

cat > build/fab/README.txt <<'TXT'
Breakout-tile panel - order notes

Board:      120 x 140 mm panel, 42 tiles, 1.6 mm FR4, 2 layers, 1 oz copper
Finish:     lead-free HASL
Mark:       remove order number / no silkscreen mark
V-score:    cut along the grid lines shown in panel-vcut-drawing.pdf
            (the same lines are in tiles-User_Drawings.gbr).
            42 tiles, 6 across x 7 down, each 19.05 mm square.
            0.4 mm deep, 60 degree, both axes, both sides.
Drill:      single tool, 1.0 mm - 250 holes, no slots.
Assembly:   hand soldered, no assembly service, no position file.
TXT

python3 tools/zipdir.py build/fab build/breakout-tiles-fab.zip
