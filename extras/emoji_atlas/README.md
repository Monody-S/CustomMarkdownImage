# 彩色 Emoji 资源

本目录为可选的离线 Noto Color Emoji 图集。将目录复制到主题的 `emoji` 子目录，在主题设置中指定 `emojiAtlas: emoji`，并安装 `color-emoji` 可选依赖即可启用。键帽、肤色、国旗和家庭等组合按完整序列匹配。仅解码命中序列所在的 WebP 分片，无资源或无对应字形时继续使用普通字体。

图集来自 [Noto Color Emoji 2D](https://github.com/googlefonts/noto-emoji/blob/e20cbc2bbec1926686be9f9bee7d1d2cfa1fea0e/2D/fonts/NotoColorEmoji.ttf)。资源经缩放、排版并重新编码为 WebP，使用 SIL Open Font License 1.1。见 [OFL.txt](OFL.txt)。

运行时至少需要 `emoji==2.15.0`。重新生成图集时使用 `emoji==2.15.0`、Pillow 和 fontTools。

```shell
python tools/build_emoji_atlas.py /path/to/NotoColorEmoji.ttf /path/to/style/emoji
```
