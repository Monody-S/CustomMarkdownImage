"""Build the offline Emoji atlas from the pinned Noto Color Emoji font."""

import hashlib
import io
import json
from pathlib import Path
import sys

import emoji
from fontTools.ttLib import TTFont
from PIL import Image

FONT_SHA256 = "15671215ab769fdc7162a045d56fd7d7e477c51b04e6b3c761d914d8fdd6cc44"
CELL = 36
COLUMNS = 16
PAGE_SIZE = COLUMNS * 16


def build(font_path: Path, output_dir: Path) -> None:
    data = font_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != FONT_SHA256:
        raise ValueError("Use the Noto Color Emoji font identified in the asset README")

    output_dir.mkdir(parents=True, exist_ok=True)
    with TTFont(io.BytesIO(data)) as font:
        cmap = font.getBestCmap()
        bitmaps = font["CBDT"].strikeData[0]
        ligatures = {
            (first, *entry.Component): entry.LigGlyph
            for lookup in font["GSUB"].table.LookupList.Lookup
            if lookup.LookupType == 4
            for subtable in lookup.SubTable
            for first, entries in subtable.ligatures.items()
            for entry in entries
        }
        mapping = {}
        for sequence in sorted(emoji.EMOJI_DATA):
            key = sequence.replace("\ufe0f", "")
            names = tuple(cmap.get(ord(char)) for char in key)
            if not names:
                continue
            glyph = names[0] if len(names) == 1 else ligatures.get(names)
            if glyph in bitmaps:
                mapping[key] = glyph

        glyphs = sorted(set(mapping.values()))
        for start in range(0, len(glyphs), PAGE_SIZE):
            page = glyphs[start : start + PAGE_SIZE]
            rows = (len(page) + COLUMNS - 1) // COLUMNS
            atlas = Image.new("RGBA", (COLUMNS * CELL, rows * CELL))
            for index, glyph in enumerate(page):
                with Image.open(io.BytesIO(bitmaps[glyph].imageData)) as bitmap:
                    icon = bitmap.convert("RGBA")
                icon = icon.crop(icon.getbbox(alpha_only=True))
                icon.thumbnail((CELL - 2, CELL - 2), Image.Resampling.LANCZOS)
                row, col = divmod(index, COLUMNS)
                x = col * CELL + (CELL - icon.width) // 2
                y = row * CELL + (CELL - icon.height) // 2
                atlas.alpha_composite(icon, (x, y))

            atlas.save(output_dir / f"atlas-{start // PAGE_SIZE:02}.webp", quality=84, method=6)
    indices = {glyph: index for index, glyph in enumerate(glyphs)}
    index = {
        "cell": CELL,
        "columns": COLUMNS,
        "page_size": PAGE_SIZE,
        "glyphs": {sequence: indices[glyph] for sequence, glyph in mapping.items()},
    }
    (output_dir / "index.json").write_text(
        json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    license_path = Path(__file__).resolve().parents[1] / "extras" / "emoji_atlas" / "OFL.txt"
    (output_dir / "OFL.txt").write_bytes(license_path.read_bytes())
    print(f"{len(mapping)} Emoji sequences, {len(glyphs)} distinct glyphs")


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
