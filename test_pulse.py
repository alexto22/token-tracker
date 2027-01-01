"""Lightweight parser checks. Only synthetic data is written."""
import unittest, tempfile, sqlite3, json
from pathlib import Path
import pulse


def record(key="first", thread="A"):
    return dict(
        timestamp="2026-12-31T14:20:10.500Z",
        type="token_usage_record",
        payload=dict(
            thread_id=thread,
            response_id=key,
            usage=dict(
                input_tokens=100,
                cached_input_tokens=80,
                output_tokens=9,
                reasoning_output_tokens=5,
                total_tokens=109,
            ),
        ),
    )


def old(n):
    return dict(
        timestamp="2026-12-31T14:20:10.500Z",
        type="event_msg",
        payload=dict(
            type="token_count",
            info=dict(
                total_token_usage=dict(total_tokens=n),
                last_token_usage=record()["payload"]["usage"],
            ),
            rate_limits=dict(
                secondary=dict(
                    window_minutes=10080, resets_at=1799199733, used_percent=20
                )
            ),
        ),
    )


class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name) / "mock"
        self.c = sqlite3.connect(":memory:")
        pulse.setup(self.c)

    def append(self, *records):
        with self.p.open("ab") as f:
            for r in records:
                f.write(
                    r
                    if isinstance(r, bytes)
                    else (json.dumps(r, separators=(",", ":")) + "\n").encode()
                )
        saved = self.c.execute("select pos,ino,mtime,modern,last from files").fetchone()
        pulse.readpart(self.c, "A", self.p, self.p.stat(), saved, 4096)
        return self.c.execute(
            "select count(*),sum(a),sum(b),sum(o) from events"
        ).fetchone()

    def test_repeated_and_foreign(self):
        self.assertEqual(
            self.append(record(), record(), record("other", "B")), (1, 20, 80, 9)
        )
        self.assertEqual(self.append(record("next")), (2, 40, 160, 18))

    def test_legacy(self):
        self.assertEqual(self.append(old(109), old(109), old(218)), (2, 40, 160, 18))
        self.assertEqual(self.append(record(), old(327)), (1, 20, 80, 9))
        self.assertEqual(
            self.c.execute("select reset,pct from quota limit 1").fetchone(),
            (1799199733, 20),
        )

    def test_partial(self):
        line = json.dumps(record(), separators=(",", ":")).encode()
        self.assertEqual(self.append(line[:90])[0], 0)
        self.assertEqual(self.append(line[90:] + b"\n")[0], 1)

    def test_large_and_truncated(self):
        self.append(b"x" * 10000 + b"\n", record(), record("next"))
        self.assertEqual(self.append()[0], 2)
        self.p.write_bytes(b"")
        self.assertEqual(self.append(record())[0], 1)


if __name__ == "__main__":
    unittest.main()
