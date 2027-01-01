# Customizing Token Tracker

Start with a fork. Build with `sh build.sh` for your Mac or `sh build.sh --universal` for both CPU architectures. The script replaces only the generated app in `build/`. Close the previous build first.

| File | What to change |
| --- | --- |
| `view.html` | Chart colors in `palette`, hover previews, filters, layout and navigation |
| `pulse.py` | Session parsing, reset detection, task grouping, time windows and cache |
| `demo.py` | Fictional projects and reproducible sample events |
| `main.swift` | Native window, mouse buttons, menus and communication with Python |
| `icon.swift` | The icon drawn at each Mac icon size |
| `Info.plist` | App name, bundle identifier and version |

For a first change, edit one chart color and compare the demo before and after. If you rename the app for distribution, choose your own bundle identifier and cache directory. Keep the MIT notice.

## Check a change

1. Run `/usr/bin/python3 -B -m unittest -v` in the source folder. Tests use synthetic records.
2. Run `sh build.sh` and `open -n "build/Token Tracker.app" --args --demo`.
3. Check all six ranges. In Current the fixture has 86 tasks, 599 responses and 8,260,674 tokens. The estimated total is 38%.
4. Select a thread, hover over a task, zoom in and fit the chart again. Use Back and Forward. Check that changing the token filter leaves the allowance estimate unchanged.
5. Describe what changed, your Mac and OS version, and which checks passed. Use only fictional data in screenshots, bug reports and test fixtures. Never attach a real Codex session or database.

The overview screenshot can be regenerated from a fresh demo instance with `open -n "build/Token Tracker.app" --args --demo --snapshot "$PWD/docs/overview.png"`. The snapshot option works only in demo mode.
