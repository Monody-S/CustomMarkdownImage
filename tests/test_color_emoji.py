import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

import pillowmd
from pillowmd._color_emoji import ColorEmojiAtlas


try:
    from emoji import analyze
except ImportError:
    analyze = None


@unittest.skipIf(analyze is None, "install the color-emoji extra")
class ColorEmojiTests(unittest.TestCase):
    sequences = ("1️⃣", "*️⃣", "👍🏻", "👍🏿", "🇨🇳", "👨‍👩‍👧‍👦", "🌸")

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.atlas = self.path / "emoji"
        self.atlas.mkdir()
        glyphs = {seq.replace("\ufe0f", ""): index for index, seq in enumerate(self.sequences)}
        (self.atlas / "index.json").write_text(
            json.dumps({"cell": 16, "columns": 2, "page_size": 4, "glyphs": glyphs}),
            encoding="utf-8",
        )
        self.colors = [(220, 30 + index * 20, 30, 255) for index in range(len(self.sequences))]
        for start in range(0, len(self.colors), 4):
            page = Image.new("RGBA", (32, 32))
            for index, rgba in enumerate(self.colors[start:start + 4]):
                page.paste(rgba, ((index % 2) * 16, (index // 2) * 16,
                                  (index % 2 + 1) * 16, (index // 2 + 1) * 16))
            page.save(self.atlas / f"atlas-{start // 4:02}.webp", lossless=True)
        self.native = pillowmd.MdStyle(path=self.path, xSizeMax=240, textColor=(0, 0, 0))
        self.style = pillowmd.MdStyle(path=self.path, emojiAtlas="emoji", xSizeMax=240,
                                     textColor=(0, 0, 0))

    def render(self, text, style=None, **kwargs):
        result = asyncio.run((style or self.style).AioRender(
            text, noDecoration=True, **kwargs))
        return result.image.convert("RGBA")

    def assertSameImage(self, a, b):
        self.assertEqual(a.size, b.size)
        self.assertIsNone(ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox())
        self.assertIsNone(ImageChops.difference(a.getchannel("A"), b.getchannel("A")).getbbox())

    def assertColor(self, image, index):
        self.assertIn(self.colors[index], set(image.getdata()))

    def test_sequences_are_single_units(self):
        text = " ".join(self.sequences)
        atlas = ColorEmojiAtlas.load(self.atlas, text)
        self.assertIsNotNone(atlas)
        expected = [part for index, seq in enumerate(self.sequences)
                    for part in (((" ", False), (seq, True)) if index else ((seq, True),))]
        self.assertEqual(list(atlas.units(text)), expected)
        for index, sequence in enumerate(self.sequences):
            self.assertColor(self.render(sequence), index)
        self.assertNotEqual(self.colors[2], self.colors[3])

    def test_markdown_layout(self):
        seq = self.sequences[2]
        for text in (f"# Title {seq}", f"1. item {seq}", f"- item {seq}",
                     f"`{seq}`", f"```text\n{seq}\n```",
                     f"| Test | Text |\n| --- | --- |\n| {seq} | yes |",
                     f"[{seq}](https://example.com/{seq})"):
            with self.subTest(text=text):
                self.assertColor(self.render(text), 2)
        wrapped = self.render("\n".join(f"{n}. {seq * 8}" for n in range(1, 20)), autoPage=True)
        self.assertColor(wrapped, 2)
        self.assertColor(self.render("plain", title=f"note {seq}"), 2)

    def test_disabled_or_missing_resource_retains_native_output(self):
        for text in ("ordinary text", "- list\n1. list", "```text\nplain\n```"):
            with patch.object(Path, "read_text", side_effect=AssertionError("read atlas for plain text")):
                self.assertSameImage(self.render(text), self.render(text, self.native))
        text = "mixed " + " ".join(self.sequences)
        native = self.render(text, self.native)
        (self.atlas / "atlas-00.webp").unlink()
        self.assertSameImage(self.render(text), native)

    def test_only_used_page_is_decoded(self):
        with patch("pillowmd._color_emoji.Image.open", wraps=Image.open) as opened:
            self.render(self.sequences[0] * 5)
        pages = [Path(call.args[0]).name for call in opened.call_args_list
                 if isinstance(call.args[0], Path) and call.args[0].suffix == ".webp"]
        self.assertEqual(pages, ["atlas-00.webp"])

    def test_text_presentation_stays_native_when_same_glyph_is_used(self):
        plain = self.sequences[-1]
        image = self.render(plain + " " + plain + "\ufe0e")
        self.assertEqual(list(image.getdata()).count(self.colors[-1]),
                         self.style.fontSize ** 2)

    def test_theme_loader_and_original_image_path(self):
        (self.path / "setting.yml").write_text("emojiAtlas: emoji\n", encoding="utf-8")
        (self.path / "elements.yml").write_text("enable: false\n", encoding="utf-8")
        style = pillowmd.LoadMarkdownStyles(self.path)
        self.assertEqual(style.emojiAtlas, "emoji")
        image_path = self.path / "🌸.png"
        Image.new("RGB", (20, 20), (30, 190, 70)).save(image_path)
        image = self.render("![](🌸.png) " + self.sequences[0], style, imagePath=self.path)
        self.assertIn((30, 190, 70, 255), set(image.getdata()))
        self.assertColor(image, 0)


if __name__ == "__main__":
    unittest.main()
