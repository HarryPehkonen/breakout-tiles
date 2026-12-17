#!/bin/sh
# The Manhattan fab archive. 0.4 mm, no holes, no cuts: one design.
set -e
cd "$(dirname "$0")/.."

rm -rf build/fab-manhattan
mkdir -p build/fab-manhattan

kicad-cli pcb export gerbers --no-x2 --subtract-soldermask \
    -l F.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
    -o build/fab-manhattan manhattan.kicad_pcb

# no holes anywhere in this design, so there is no drill file to send
if kicad-cli pcb export drill --format excellon --drill-origin absolute \
        -o build/fab-manhattan manhattan.kicad_pcb 2>/dev/null; then
    # an empty drill file confuses a fab more than a missing one
    if [ -f build/fab-manhattan/manhattan.drl ] && \
       [ "$(grep -c '^X' build/fab-manhattan/manhattan.drl || true)" = "0" ]; then
        rm -f build/fab-manhattan/manhattan.drl
    fi
fi

kicad-cli pcb export pdf --mode-single -l F.Cu,F.SilkS,Edge.Cuts \
    -o build/fab-manhattan/panel-drawing.pdf manhattan.kicad_pcb
kicad-cli pcb export pdf --mode-single --mirror -l B.SilkS,Edge.Cuts \
    -o build/fab-manhattan/panel-back.pdf manhattan.kicad_pcb

cat > build/fab-manhattan/README.txt <<'TXT'
Manhattan breakout tiles - order notes

Board:      133.6 x 147.8 mm, 0.6 mm FR4, 2 layers, 1 oz copper
Finish:     lead-free HASL (0.6 mm is the thinnest that still allows it)
Mark:       remove order number / no silkscreen mark
Designs:    ONE. Single rectangular panel, no v-cut, no slots, no tabs.
            The 90 tiles are separated by the customer after receipt; the grid
            is printed on the silkscreen (see panel-drawing.pdf).
            9 columns x 10 rows of 14 mm tiles on a 0.6 mm gap.
Drill:      NONE. This design has no plated holes at all; every connection is
            a surface pad. No drill file is supplied, and none is needed.
Assembly:   hand soldered, no assembly service, no position file.
TXT

python3 tools/zipdir.py build/fab-manhattan build/manhattan-fab.zip
