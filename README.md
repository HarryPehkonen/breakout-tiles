# breakout-tiles

SMD packages on 0.1 in pins, for Manhattan/breadboard work. One 100 mm square
sheet of tiles, V-scored, snap them off as needed.

![panel](build/panel-annot.png)

## The tile

19.05 x 19.05 mm (0.75 in square). Two rows of plated holes on 2.54 mm pitch,
15.24 mm apart. 1.0 mm drill, 1.6 mm pad: takes a 0.64 mm square header post, a
DIP socket pin, or a piece of 0.8 mm wire. Up to 7 pins a row, so up to 14 pins
a tile.

The package sits in the middle, rotated 90 degrees so its pad rows run parallel
to the hole rows. Hole N is pin N, and the silk prints N beside every hole.

## Why the geometry is what it is

- **One tile size, not one per package.** The panel is V-scored, and V-score
  needs a cut that runs edge to edge: a grid of identical squares is the only
  layout that allows it. One size also means one order covers every package.
- **Rows 15.24 mm apart, holes at the ends.** The fan-out from a 0.65 mm pitch
  package to 2.54 mm holes needs about 5 mm of run. Put the holes along the
  tile's sides and the traces have to squeeze between neighbouring holes -- a
  short at every pin. Put them at the ends and each trace has the length of the
  tile to spread out in.
- **Escape straight out of the pad row first.** A 1.4 mm long pad at 0.65 mm
  pitch is cornered by a trace that starts fanning immediately; the 1.2 mm
  straight segment is what keeps DRC at zero.
- **Silk inset 0.6 mm.** The V-score takes the first 0.4 mm of the tile edge, so
  a frame drawn on the edge would be cut in half when the tile snaps off.

## Tiles in this panel

| package | tiles | what it is for |
|---|---|---|
| SOT-23-5 | 8 | LTC4054 chargers, single gates, small regulators |
| SOT-23-3 | 3 | 2N7002-class FETs, BZX84 zeners |
| SOT-23-6 | 2 | dual FETs and diodes |
| SOIC-8 | 4 | op-amps, small logic |
| TSSOP-14 | 5 | SN74HCS00PWR / SN74HCS02PWR |
| SOIC-14 | 2 | 74HCU04 in SOIC, quad gates |
| SMA | 1 | 1N4007 SMD (M7), CUS10S30-class rectifiers |

25 tiles, 5 x 5. Six panels is 150 tiles.

## Not here yet

- **SOT-223** (LM1117, AMS1117 -- 200 on the shelf) needs its own tile: the tab
  is a pad on the opposite side, so it is three pins plus a tab, not two rows.
- **SOT-89** (CL25N8) and **DPAK** (LM317M): same tab problem.
- **SOD-323 / SOD-523** diodes are two pins: cheap to add, low value, since a
  diode wires straight into a breadboard anyway.
- **QFN/DFN** are not breadboard material at any tile size.

## Build

    /usr/bin/python3 tools/gen_tiles.py     # writes tiles.kicad_pcb + Breakout.pretty
    ./tools/ci.sh                           # regenerate, DRC, assert the gate

`pcbnew` needs the system interpreter; a venv without it fails at import.

## Ordering

1.6 mm, HASL lead-free, 100 x 100 mm, 6 pieces. V-score on both axes; the cut
lines are on `Dwgs.User` and the panel outline is the only thing on `Edge.Cuts`.
