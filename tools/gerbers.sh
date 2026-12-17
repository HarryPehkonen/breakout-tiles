#!/bin/sh
# The fab archive: what goes to JLCPCB, generated from the committed board.
set -e
cd "$(dirname "$0")/.."

rm -rf build/fab
mkdir -p build/fab

# Copper, mask, silk and outline ONLY. No V-cut layer, no slots, no tabs -- that
# is what keeps this one design at the fab. The tile grid is printed on the
# silkscreen as a cutting guide, and the panel is separated by hand afterwards.
kicad-cli pcb export gerbers --no-x2 --subtract-soldermask \
    -l F.Cu,B.Cu,F.Paste,F.SilkS,F.Mask,Edge.Cuts \
    -o build/fab tiles.kicad_pcb

kicad-cli pcb export drill --format excellon --drill-origin absolute \
    --generate-map -o build/fab tiles.kicad_pcb

# a drawing showing where the cuts go
kicad-cli pcb export pdf --mode-single -l F.Cu,F.SilkS,Edge.Cuts \
    -o build/fab/panel-drawing.pdf tiles.kicad_pcb

cat > build/fab/README.txt <<'TXT'
Breakout-tile panel - order notes

Board:      132.8 x 154.4 mm, 1.6 mm FR4, 2 layers, 1 oz copper
Finish:     lead-free HASL
Mark:       remove order number / no silkscreen mark
Designs:    ONE. This is a single rectangular panel with no v-cut, no slots
            and no tabs. The 42 tiles are separated by the customer after
            receipt; the grid is printed on the silkscreen as a cutting guide
            (see panel-drawing.pdf). 6 columns x 7 rows of 19.05 mm tiles,
            separated by 2.5 mm of bare laminate so a saw kerf clears the pads.
Drill:      single tool, 1.0 mm - 250 holes, no slots.
Assembly:   hand soldered, no assembly service, no position file.
TXT

python3 tools/zipdir.py build/fab build/breakout-tiles-fab.zip
