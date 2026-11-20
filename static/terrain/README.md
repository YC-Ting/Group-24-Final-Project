# Campus elevation tiles

These six 256 × 256 PNGs are derived from zoom 14 Terrarium tiles from
[Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/).
They cover the NTHU main campus and nearby map edges. Source template:
`https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`.

Generate them with `python scripts/refresh_campus_terrain.py`. The script keeps
the bundled campus boundary and the
[Shibajianshan park boundary](https://www.openstreetmap.org/way/220025982),
then blends toward level ground across a narrow margin extending roughly
70 m outside the edges. The rest of the surroundings remain flat.
The heights are relative to a 60 m reference so that
land beyond the tiles also meets the surrounding plane.

The running track and its infield use a level surface to remove height
variation from the coarse DEM. The surrounding terrain blends into the track.

The RGB channels encode the relative heights as
`red * 256 + green + blue / 256 - 32768`. The map draws slopes at a 1.2×
vertical scale with hillshade.
