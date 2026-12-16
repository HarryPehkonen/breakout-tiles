# breakout-tiles

SMD packages on 0.1 in pins, for Manhattan and breadboard work. One V-scored
sheet, snap the tiles off as needed.

![panel](docs/panel.png)

![3D](docs/panel-3d.png)

## The tile

19.05 mm square (0.75 in). Two rows of plated holes on 2.54 mm pitch, 15.24 mm
apart. 1.0 mm drill, 1.6 mm pad: takes a 0.64 mm square header post, a DIP socket
pin, or a piece of 0.8 mm wire. Up to 7 pins a row.

The package sits in the middle, rotated until its pads fall into one or two rows;
the holes go in those same rows. Hole N is pin N, and the silk prints N beside
every hole.

Breadboard: yes. Pins land on the 0.1 in grid, the rows are 6 holes apart, and
the tile sits on the header pins above the board. It spans 6 columns, so it uses
up real estate -- Manhattan is where it is most at home, since it glues down to
copper clad and takes 0.8 mm wire in any hole.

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
| SMA | 2 | M7 (1N4007 SMD), CUS10S30-class rectifiers |
| MSOP-8 | 2 | small op-amps |
| TSSOP-8 | 2 | small logic and drivers |
| SC-70-5 | 2 | single gates, tiny regulators |
| SC-70-6 | 2 | dual gates, small switches |
| SOT-323 | 2 | 3-pin signal parts |
| SOT-223 | 2 | LM1117 / AMS1117 regulators |
| SOT-89 | 2 | CL25N8 current sources |

35 tiles, 5 x 7, on a 100 x 150 mm panel.

**Tab packages.** SOT-223's tab is the same pin as 2, so the tile brings out
three holes and the tab stays a large solder pad, wired to pin 2's net. SOT-89
has no tab pad in the library footprint, so its tile is a single row of three.

## Not covered

- **16 pins and up** (`SOIC-16`, `TSSOP-16`): 8 a row does not fit 7 at
  19.05 mm. Needs a 20.32 mm tile, which breaks the uniform grid.
- **QFN/DFN**: not breadboard material at any tile size.
- **SOT-23-8 and SOT-563**: they fit the envelope but fail clearance with the
  current 0.2 mm trace; they need a thinner trace and a longer escape first.

`tools/probe_types.py` builds a candidate alone and lets DRC answer, so "will
this chip fit a tile" is measured rather than assumed.

## Build

    /usr/bin/python3 tools/gen_tiles.py     # tiles.kicad_pcb + Breakout.pretty
    ./tools/ci.sh                           # regenerate, shape gate, DRC

`pcbnew` needs the system interpreter; a venv without it fails at import.

## Ordering

1.6 mm, HASL lead-free, 100 x 150 mm, 6 pieces. V-score both axes: the cut lines
are on `Dwgs.User`, the panel outline is the only thing on `Edge.Cuts`.
