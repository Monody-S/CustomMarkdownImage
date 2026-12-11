"""Optional, theme-local color Emoji resources for the Markdown renderer."""

import json
from itertools import groupby
from pathlib import Path

from PIL import Image


def _matches(analyze, text):
    for token in analyze(text):
        start, end = token.value.start, token.value.end
        # U+FE0E explicitly requests text presentation.
        if text[end:end + 1] != "\ufe0e":
            yield start, end, text[start:end]


class ColorEmojiAtlas:
    """Load just the glyphs needed for a single render, retaining original text."""

    def __init__(self, analyze, icons):
        self._analyze = analyze
        self._icons = icons
        self._scaled = {}

    @classmethod
    def load(cls, path: Path, *texts: str):
        try:
            from emoji import analyze
        except ImportError:
            return None

        # No resource I/O for a message containing no Emoji.
        sequences = {sequence for text in texts for _, _, sequence in _matches(analyze, text)}
        if not sequences:
            return None

        try:
            index = json.loads((path / "index.json").read_text(encoding="utf-8"))
            cell, columns, page_size = (index[key] for key in ("cell", "columns", "page_size"))
            if not all(type(value) is int and value > 0 for value in (cell, columns, page_size)):
                raise ValueError("Invalid Emoji atlas dimensions")
            glyphs = index["glyphs"]
            if not isinstance(glyphs, dict):
                raise ValueError("Invalid Emoji glyph mapping")
            selected = {
                sequence: glyphs[sequence.replace("\ufe0f", "")]
                for sequence in sequences
                if sequence.replace("\ufe0f", "") in glyphs
            }
            if not selected:
                return None
            if any(type(glyph) is not int or glyph < 0 for glyph in selected.values()):
                raise ValueError("Invalid Emoji glyph index")

            # Decode each required page only once; keep small cropped icons.
            icons = {}
            for page, indices in groupby(sorted(set(selected.values())), key=lambda glyph: glyph // page_size):
                with Image.open(path / f"atlas-{page:02}.webp") as atlas:
                    for glyph in indices:
                        row, col = divmod(glyph % page_size, columns)
                        x, y = col * cell, row * cell
                        if x + cell > atlas.width or y + cell > atlas.height:
                            raise ValueError("Emoji glyph lies outside the atlas")
                        icons[glyph] = atlas.crop((x, y, x + cell, y + cell)).convert("RGBA")
        except (OSError, KeyError, TypeError, ValueError):
            return None
        return cls(analyze, {sequence: icons[glyph] for sequence, glyph in selected.items()})

    def spans(self, text: str):
        return {
            start: (end, sequence)
            for start, end, sequence in _matches(self._analyze, text)
            if sequence in self._icons
        }

    def units(self, text: str):
        spans = self.spans(text)
        offset = 0
        while offset < len(text):
            if offset in spans:
                end, sequence = spans[offset]
                yield sequence, True
                offset = end
            else:
                yield text[offset], False
                offset += 1

    def measure(self, font, text: str):
        if self.spans(text):
            sizes = [(font.size, font.size) if is_emoji else font.GetSize(unit)
                     for unit, is_emoji in self.units(text)]
            return sum(size[0] for size in sizes), max(size[1] for size in sizes)
        return font.GetSize(text)

    def icon(self, text: str, size: int):
        if text not in self._icons:
            return None
        key = (text, size)
        if key not in self._scaled:
            self._scaled[key] = self._icons[text].resize((size, size), Image.Resampling.LANCZOS)
        return self._scaled[key]
