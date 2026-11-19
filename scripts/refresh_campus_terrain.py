"""Build local Terrarium tiles, retaining elevation in campus and Shibajianshan."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter
import requests


ROOT = Path(__file__).resolve().parents[1]
ZOOM = 14
TILE_SIZE = 256
X_TILES = range(13697, 13700)
Y_TILES = range(7026, 7028)
DATUM_METRES = 60
EDGE_PIXELS = 7
SOURCE = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium"


def pixel(lon, lat):
    world = 2**ZOOM
    x = (lon + 180) / 360 * world
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * world
    return ((x - X_TILES.start) * TILE_SIZE - 0.5, (y - Y_TILES.start) * TILE_SIZE - 0.5)


def terrain_mask(rings):
    area = Image.new("L", (len(X_TILES) * TILE_SIZE, len(Y_TILES) * TILE_SIZE))
    draw = ImageDraw.Draw(area)
    for ring in rings:
        draw.polygon([pixel(*point) for point in ring], fill=1)
    # Accumulate the distance inward, leaving every pixel outside the rings at zero.
    distance = Image.new("L", area.size)
    for _ in range(EDGE_PIXELS):
        area = area.filter(ImageFilter.MinFilter(3))
        distance = ImageChops.add(distance, area)
    return distance


def flatten_tile(raw, mask):
    weights = [t * t * (3 - 2 * t) for t in (i / EDGE_PIXELS for i in range(EDGE_PIXELS + 1))]
    rgb = Image.new("RGB", raw.size)
    scaled = []
    for (red, green, blue), distance in zip(raw.getdata(), mask.getdata()):
        offset = (red - 128) * 65536 + green * 256 + blue - DATUM_METRES * 256
        value = 128 * 65536 + round(offset * weights[distance])
        scaled.append((value >> 16, (value >> 8) & 255, value & 255))
    rgb.putdata(scaled)
    return rgb


def download(x, y):
    response = requests.get(f"{SOURCE}/{ZOOM}/{x}/{y}.png", timeout=(5, 15))
    response.raise_for_status()
    return response.content


def generate(source=download):
    campus = json.loads((ROOT / "data/campus_scenery.json").read_text(encoding="utf-8"))["boundary"]
    park = json.loads((ROOT / "data/shibajianshan_park.geojson").read_text(encoding="utf-8"))
    mask = terrain_mask([*campus, park["geometry"]["coordinates"][0]])
    coordinates = [(x, y) for x in X_TILES for y in Y_TILES]
    with ThreadPoolExecutor(max_workers=4) as pool:
        images = list(pool.map(lambda xy: source(*xy), coordinates))

    for (x, y), content in zip(coordinates, images):
        left, top = (x - X_TILES.start) * TILE_SIZE, (y - Y_TILES.start) * TILE_SIZE
        tile_mask = mask.crop((left, top, left + TILE_SIZE, top + TILE_SIZE))
        path = ROOT / "static" / "terrain" / str(ZOOM) / str(x) / f"{y}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(BytesIO(content)) as raw:
            if raw.size != (TILE_SIZE, TILE_SIZE):
                raise ValueError(f"Unexpected source tile size for {x}/{y}: {raw.size}")
            flatten_tile(raw.convert("RGB"), tile_mask).save(path, optimize=True)


if __name__ == "__main__":
    generate()
