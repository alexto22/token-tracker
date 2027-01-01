"""Synthetic Codex-shaped data for local previews and tests. No user files."""
import datetime as dt
import json
import random
import sqlite3

END = int(dt.datetime(2026, 10, 14, 18, 0).timestamp())
THREADS = [
    (
        "Build the transit map",
        "Metro",
        "Make the station labels readable at low zoom.",
        "I shortened overlapping labels and kept transfer stations visible. The map now fits a phone screen.",
    ),
    (
        "Improve search ranking",
        "Library",
        "Prioritize exact title matches.",
        "Exact titles now appear first. Partial matches keep their previous order.",
    ),
    (
        "Add keyboard navigation",
        "Metro",
        "Let me move between stops with the arrow keys.",
        "Arrow keys now select the next or previous stop.",
    ),
    (
        "Profile image loading",
        "Gallery",
        "Which thumbnails slow down the grid?",
        "I measured thumbnail loads and added lazy loading for offscreen images.",
    ),
    (
        "Write release notes",
        "Library",
        "Draft a short release note for readers.",
        "The draft covers faster search and the new reading list.",
    ),
    (
        "Check contrast",
        "Metro",
        "Review the map in dark mode.",
        "I adjusted the secondary labels and checked the route legend.",
    ),
]


def generate(folder):
    rng = random.Random(12345)
    start = END - 36 * 3600
    with sqlite3.connect(folder / "state_5.sqlite") as s, sqlite3.connect(
        folder / "thread_history_1.sqlite"
    ) as h:
        s.executescript(
            """
        CREATE TABLE threads(id,rollout_path,updated_at,name,title,cwd);
        CREATE TABLE thread_spawn_edges(child_thread_id,parent_thread_id);
        """
        )
        h.executescript(
            """
        CREATE TABLE thread_turns(thread_id,turn_id,root_turn_id,started_at,completed_at,status,rollout_ordinal);
        CREATE TABLE thread_items(thread_id,turn_id,item_type,item_json,rollout_ordinal);
        """
        )
        for n, (title, project, prompt, reply) in enumerate(THREADS):
            thread = f"demo-{n}"
            log = folder / (thread + ".jsonl")
            s.execute(
                "insert into threads values(?,?,?,?,?,?)",
                (thread, str(log), END, title, title, project),
            )
            with log.open("w") as f:

                def emit(t, kind, payload):
                    stamp = dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()
                    f.write(
                        json.dumps(
                            dict(timestamp=stamp, type=kind, payload=payload),
                            separators=(",", ":"),
                        )
                        + "\n"
                    )

                if n == 0:
                    for t, pct in [(start, 0), (END, 38)]:
                        emit(
                            t,
                            "event_msg",
                            dict(
                                type="token_count",
                                rate_limits=dict(
                                    primary=dict(
                                        window_minutes=10080,
                                        resets_at=start + 604800,
                                        used_percent=pct,
                                    )
                                ),
                            ),
                        )
                for j in range(36):
                    if (
                        16 <= j <= 23
                        or rng.random() > [0.88, 0.73, 0.55, 0.42, 0.38, 0.32][n]
                    ):
                        continue
                    key = f"{thread}-{j}"
                    t = start + j * 3600 + rng.randint(0, 900)
                    h.execute(
                        "insert into thread_turns values(?,?,?,?,?,?,?)",
                        (thread, key, key, t, t + 1500, "completed", j),
                    )
                    for order, (kind, body) in enumerate(
                        [
                            (
                                "userMessage",
                                dict(content=[dict(type="text", text=prompt)]),
                            ),
                            ("agentMessage", dict(phase="final_answer", text=reply)),
                        ]
                    ):
                        h.execute(
                            "insert into thread_items values(?,?,?,?,?)",
                            (thread, key, kind, json.dumps(body), order),
                        )
                    for k in range(rng.randint(2, 12)):
                        count = rng.randint(900, 5500) * (6 - n)
                        emit(
                            t + k * 90,
                            "token_usage_record",
                            dict(
                                thread_id=thread,
                                turn_id=key,
                                response_id=f"{key}-{k}",
                                usage=dict(
                                    input_tokens=count,
                                    cached_input_tokens=int(count * 0.72),
                                    output_tokens=int(count * 0.09),
                                ),
                            ),
                        )
