# Bodycam

A short first-person bodycam horror game for Omarchy's Game Vibes: one HTML file, three.js, no image or audio files.

You have a flashlight, a dark corridor, and one goal: get out the door at the far end alive. Each thing down there answers to something different: light, sound, or where you step. The game doesn't explain them. When you die you get one line about what killed you; the rest is yours to work out. Your best time out is kept.

| Dark theme | Light theme |
|---|---|
| ![The corridor in a dark theme](docs/dark-theme.jpg) | ![The same corridor in a light theme](docs/light-theme.jpg) |

This is a port of [BODYCAM — Corridor A](https://bodycam-crawler.vercel.app) to the Game Vibes frame (theme colours, Esc to pause, Q back to the list, a saved best).

## Install

```bash
omarchy games vibes install https://github.com/klmtseng/omarchy-bodycam-game
```

## Controls

| Key | Does |
|---|---|
| `W` `S` / `↑` `↓` | Walk forward, back |
| `A` `D` | Step sideways |
| `←` `→` / mouse | Turn; the mouse also looks up and down (click the view to capture it) |
| `Shift` | Run (loud) |
| `C` | Creep (silent) |
| `Space` / `F` | Flashlight on or off; `Space` also starts a round |
| `Esc` / `P` | Pause; `Q` while paused goes back to Game Vibes |
| `M` | Sound on or off |

Headphones help: footsteps, breathing and clicks are panned to where they come from.

## Differences from the original

- Keyboard first: the arrow keys turn instead of strafing, so the game can be played without a mouse.
- English only, and no touch controls.
- Colours come from the desktop theme. In a light theme the corridor is a pale haze instead of darkness; the rules are the same.
- Two of the original's fifteen monster sets (6 and 11) are left out of the draw, because no way through them is known.

## Tests

Render path on a real GPU and on SwiftShader (needs Playwright's Chromium, Pillow and numpy; prints each mode's diagnostics line and ends with `RESULT: PASS|FAIL`): `python3 tests/render_tiers.py --three /path/to/three.min.js`

## Credits

- The original game started from a prompt shared by **徐人崢** (尼可老爹 · [尼可創意](https://nicomedia.com.tw)) — [original post](https://www.facebook.com/share/v/1A7bnqe27v/?mibextid=wwXIfr). Thank you for sharing it.
- Built with a lot of help from AI coding assistants.
- [three.js](https://threejs.org/) (MIT), from the copy Game Vibes keeps beside its games.

## License

[MIT](LICENSE)
