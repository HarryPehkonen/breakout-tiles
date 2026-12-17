# breakout-tiles

SMD packages on 0.1 in pins, for Manhattan and breadboard work. One V-scored
sheet, snap the tiles off as needed.

![panel](docs/panel.png)

## The tile

19.05 mm square (0.75 in). Two rows of plated holes on 2.54 mm pitch, 15.24 mm
apart. 1.0 mm drill, 1.6 mm pad: takes a 0.64 mm square header post, a DIP socket
pin, or a piece of 0.8 mm wire. Up to 7 pins a row.

All the copper is on the front. There are no traces, no pours and no vias on the
back, so a tile can be glued flat onto copper clad without shorting anything to
the island underneath it.

The package sits in the middle, rotated until its pads fall into rows; the holes
go on the same sides. Hole N is pin N, and the silk prints N beside every hole.

Breadboard: yes. Pins land on the 0.1 in grid, the rows are 6 holes apart, and
the tile rides above the board on the header pins. It spans 6 columns, so it uses
up real estate -- Manhattan is where it is most at home.

## Why the geometry is what it is

- **One tile size, not one per package.** The panel is V-scored, and V-score
  needs a cut that runs edge to edge: a grid of identical squares is the only
  layout that allows it. One size also means one order covers every package.
- **Holes at the tile's ends.** The fan-out from a 0.65 mm pitch package to
  2.54 mm holes needs about 5 mm of run. A hole column along the tile's sides
  makes every trace squeeze between two holes -- a short at every pin.
- **A 1.2 mm straight escape out of each pad row** before the trace fans
  sideways. At 0.65 mm pitch a trace that angles immediately corners the
  neighbouring pad.
- **A tab package's lead decides its row, not its tab.** The tab is the big pad
  on the same pin, and if it sets the row the pin lands under the part's own body
  and every neighbouring trace has to cross it. The tab keeps its big pad and is
  wired to the pin's hole separately -- which is also the pad you solder for heat.
- **Silk inset 0.6 mm**, because the V-score takes the first 0.4 mm of the edge.

## Tiles in this panel

| package | tiles | for |
|---|---|---|
| SOT-23-5 | 7 | LTC4054 chargers, single gates, small regulators |
| TSSOP-14 | 4 | SN74HCS00PWR / SN74HCS02PWR |
| SOIC-8 | 3 | op-amps, small logic |
| SOT-23-3 | 2 | 2N7002-class FETs, BZX84 zeners |
| SOT-23-6 | 1 | dual FETs and diodes |
| SOIC-14 | 2 | quad gates, 74HCU04 in SOIC |
| SMA | 2 | M7 (1N4007 SMD) rectifiers |
| MSOP-8 | 2 | small op-amps |
| TSSOP-8 | 2 | small logic and drivers |
| SC-70-5 | 2 | single gates, tiny regulators |
| SC-70-6 | 2 | dual gates, small switches |
| SOT-323 | 2 | 3-pin signal parts |
| SOT-223 | 2 | LM1117 / AMS1117 regulators |
| SOT-89 | 2 | CL25N8 current sources |
| SOD-323 | 2 | CUS10S30 rectifiers |
| SOD-523 | 2 | 1N914BWT small-signal diodes |
| DPAK | 2 | LM317M, tab is pin 2 |

41 tiles, plus one spare SOT-23-5 filling the grid: **42 tiles, 6 x 7, on a
120 x 140 mm panel.**

**Tab tiles carry no pin numbers.** A tab package leaves about 0.7 mm between its
leads and the hole row, and the frame sits 0.5 mm outside the holes, so a number
would land on a pad or off the tile. The holes sit directly over their own leads,
in order, so those tiles read without them.

## Not covered

- **Chip passives** (0402/0603/0805/1206). A 0402 belongs next to the part it
  serves, not on a breadboard adapter.
- **32-pin QFN** (LCMXO2) and the ESP32 modules: not tile material.
- **16 pins and up** (`SOIC-16`, `TSSOP-16`): 8 a row does not fit 7 at
  19.05 mm, and a bigger tile breaks the uniform grid.
- **SOT-23-8 and SOT-563**: they fit the envelope but fail clearance with the
  current 0.2 mm trace; they need a thinner trace and a longer escape first.

`tools/probe_types.py` builds a candidate alone and lets DRC answer, so "will
this chip fit a tile" is measured rather than assumed.

## Build

    /usr/bin/python3 tools/gen_tiles.py     # tiles.kicad_pcb + Breakout.pretty
    ./tools/ci.sh                           # regenerate, shape gate, DRC

`pcbnew` needs the system interpreter; a venv without it fails at import.

## Ordering: one design, no cuts

1.6 mm, lead-free HASL, 120 x 140 mm. **No V-cut, no slots, no tabs** -- and
that is the point, not an omission.

JLCPCB charges per design the moment the artwork is separable, by v-cut,
milling *or* slots. Their own guidance for a prototype is to keep every design
inside one rectangular outline with no separation at all, and split it after
receipt. The tile grid is therefore printed on the **silkscreen**, which is
their worked example too: a printed line is not a cut, so the panel stays one
design and costs one board.

**The tiles are spaced 2.5 mm apart so a saw works.** That gap is bare laminate,
and the silk guide runs down its middle: a 2.4 mm thin-kerf blade centred on the
line cuts nothing but laminate, and each tile comes off at its full 19.05 mm with
its annular rings intact. Without the gap the same blade takes 1.2 mm off each
tile, which lands inside the pads -- the tile has 9.525 mm of half-width against
8.42 mm of copper.

Fifteen straight cuts, not 42: trims the border, then five down and six across
inside the block. Set the fence once to a 21.55 mm step and repeat.

    ./tools/gerbers.sh        # build/fab + build/breakout-tiles-fab.zip

## The Manhattan tiles (manhattan.kicad_pcb)

A second design for glue-down, wire-point-to-point work on copper clad.
Ordered at **0.6 mm**: the thinnest thickness that still gets lead-free HASL,
and still light enough for a knife to score.

- **No holes at all.** No drilling, no plating, nothing to catch a knife -- which
  is what keeps the sheet thin: 0.6 mm, no drilling to pay for.
- **The part keeps its own land, and every pin gets a second pad outside it.**
  The wire pad sits outboard of the footprint, joined by a short straight trace,
  so the two are visibly different things: the part's land stays exactly as the
  datasheet draws it, and the wire lands on a pad you can see.
- **The wire pad is 0.8 x 1.6 mm, narrowed to fit the row.** At 0.65 mm pitch that
  means 0.4 mm wide with 0.25 mm between neighbours. A wider palm at that pitch
  would short, and widening the pitch instead forces a fan whose traces graze the
  pad next door -- both were tried and both failed DRC.
- **Tiles 14 mm square, gap 0.2 mm, one silkscreen line down the middle.** A
  SOIC-14 spans 7.62 mm and still needs a wire pad and a label either side.
  90 tiles, 9 x 10, on 133.6 x 147.8 mm.
- The label stands on end in the left margin; no pin numbers, because at 0.65 mm
  pitch there is nowhere to put them.

    /usr/bin/python3 tools/gen_manhattan.py
    /usr/bin/python3 tools/check_manhattan.py manhattan.kicad_pcb
    ./tools/gerbers-manhattan.sh

The checker refuses a through-hole, a pin with no wire pad outside the footprint,
a gap that is not 0.2 mm, and a tile with no pads at all.

**Cutting 0.6 mm:** score on the printed line, both faces, and snap -- a few more
passes than 0.4 mm, and 3.4x stiffer, which helps if you ever stencil it. Shears
cut it too, but they shear and bend, and a 14 mm tile doesn't recover from that.
