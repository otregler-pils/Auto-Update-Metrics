# Auto Update Metrics

A Glyphs 3 plugin that keeps your metrics keys in sync automatically, so you never have to press **Glyph → Update Metrics** (⌃⌘M) again.

## What it does

- Watches the glyph you are editing. When its outline or width changes, it runs *Update Metrics* about a third of a second after you stop editing (it waits until you release the mouse while dragging points).
- Also updates every glyph whose metrics keys reference the edited glyph, recursively. Edit `n`, and `h`, `m` and anything set to `=n`, `=n+20` or `=|n` follow, including glyphs that in turn reference those.
- Syncs a glyph's metrics as soon as you open it, so out-of-sync (red) keys disappear.
- Works per master: editing `n` in Bold updates only the Bold master.
- Changes go through the normal undo stack, so ⌘Z reverts them.

## Installation

1. Download `AutoUpdateMetrics-1.0.0.zip` from [Releases](../../releases) and unzip it.
2. Double-click `Auto Update Metrics.glyphsPlugin`. Glyphs installs it.
3. Restart Glyphs.

## Usage

Toggle it with **Glyph → Auto Update Metrics**. The checkmark shows whether it is on, and the setting is remembered between launches. The Macro Panel shows `Auto Update Metrics: ON/OFF` when you toggle it, plus any errors.

## Limitations

- Only master layers are synced. Brace and bracket layers are left alone.
- To find dependent glyphs, the plugin scans the metrics keys of the whole font on each sync. On very large fonts this may cause a short pause after editing.

## Requirements

Glyphs 3

## License

MIT, see [LICENSE](LICENSE).

---

Made by [Ondřej Trégler](https://pilstype.com) · PILS Type
