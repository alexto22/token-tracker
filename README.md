# Token Tracker

**See which Codex threads used your tokens.** Token Tracker is a local macOS app that shows how usage builds up over time. Pick a colored segment to open a thread, then hover over a task to see the question and the beginning of the reply.

![Token Tracker showing six fictional projects in a stacked timeline](docs/overview.png)

Both screenshots use synthetic data. Token Tracker is an independent project and is not affiliated with OpenAI.

## Try it on your Mac

You need macOS 13 or later and Apple’s Command Line Tools with Swift and `/usr/bin/python3`. The app uses the Python standard library. No API key, package manager, or hosted service is required. The preview targets Apple Silicon and Intel Macs. Testing so far covers Apple Silicon on macOS 26.2.

**Build from source** by downloading the source ZIP or cloning this repository. Open Terminal in the extracted project directory. If needed, install the developer tools with `xcode-select --install` first.

```sh
/usr/bin/python3 -B -m unittest
sh build.sh
open -n "build/Token Tracker.app" --args --demo
```

Demo mode creates fictional sessions in a temporary directory. It leaves your Codex history alone. Quit the demo, then open `build/Token Tracker.app` normally to see your local usage. You can move the app to Applications.

**Prebuilt preview** — unzip the universal Mac download and open Token Tracker. It uses the same system Python prerequisite. The preview has an ad hoc signature and no Apple notarization. macOS may block the downloaded copy. Building from the reviewed source is the recommended route.

## Explore your usage

- **Current** starts at the most recent detected allowance reset. Other tabs show the trailing hour, 24 hours, 7 days, 30 days, or all available history.
- **All threads** stacks usage by response time. Pick any segment or select a thread from the hover list. The overview uses a linear scale.
- **One thread** shows one bar per Codex turn, ordered by start time. A five-hour task stays together. Its bar height uses a square-root scale to keep small tasks visible. Hover for counts and a preview of the reply or latest visible progress update.
- **Group agents** includes child activity with its parent when Codex records that relationship. Use the token filter to exclude cached input or show only output.
- Use **−**, **+**, and **Fit all** to adjust the chart. Mouse Back or ⌘[ returns to All threads. Forward or ⌘] reopens the thread. Both actions are also in the Go menu.

![A task preview with a fictional transit map question and reply](docs/task.png)

## What the numbers mean

The total is fresh input + cached input + output. Reasoning tokens already included in output are counted once. Token Tracker deduplicates response IDs. For older logs, it uses the last call when cumulative counts change. Missing logs, older formats, and overlapping tasks can reduce accuracy.

**Est. weekly % is an estimate.** For each reset period, the app multiplies reported account usage by the thread’s fraction of all locally recorded tokens. If the account used 40% and a thread accounted for one quarter of local tokens, the estimate is 10% of a weekly allowance. Actual charges can differ by model, cache use, and activity on other devices. Filters leave these estimates unchanged. Ranges spanning resets sum percentage points and can exceed 100%. A dash means an estimate is unavailable.

The app uses a scheduled reset when it has elapsed and the first local report of a changed deadline for an early reset. Reports can lag. Only responses recorded within the selected period count toward that view.

## Privacy and compatibility

Token Tracker reads local Codex SQLite databases and JSONL session logs. It makes no model calls, starts no web server and sends no telemetry. Thread titles, folder names and message previews can be visible on screen. Use demo mode for screenshots.

The default data directory is `~/.codex`. The app honors `CODEX_HOME` when set in its launch environment. It expects `state_5.sqlite` with thread and agent records. Task details rely on `thread_history_1.sqlite`. These are internal formats that may change. Without turn history, task grouping and previews are limited. Without weekly reports, try a rolling range instead of Current. The initial index can take time. The app refreshes about every 15 seconds and stops when you quit.

The cache in `~/Library/Caches/org.tokentracker.desktop/` stores counts, IDs, timestamps, quota snapshots and file positions per data directory. Message previews are read on demand. Quit the app and move the cache folder aside to rebuild the index. Avoid sharing logs or cache files.

## Make your own version

Fork the project, edit it and rerun `sh build.sh`. Start with [the contributor guide](CONTRIBUTING.md) for a map of the code and small changes to try.

Released under the [MIT License](LICENSE). Keep the copyright and license notice when redistributing your version.
