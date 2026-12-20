import asyncio
import unittest

from PIL import ImageChops

import pillowmd


class LineBreakTests(unittest.TestCase):
    def test_markdown_line_endings(self):
        style = pillowmd.MdStyle()
        markdown = "# 标题\n\nA\nB\n\n1. 列表"
        expected = asyncio.run(style.AioRender(markdown, noDecoration=True)).image.convert("RGB")
        single_line = asyncio.run(style.AioRender("A B", noDecoration=True)).image
        self.assertGreater(expected.height, single_line.height)
        for separator in ("\r\n", "\r"):
            with self.subTest(separator=separator):
                actual = asyncio.run(style.AioRender(markdown.replace("\n", separator), noDecoration=True)).image.convert("RGB")
                self.assertEqual(actual.size, expected.size)
                self.assertIsNone(ImageChops.difference(actual, expected).getbbox())
