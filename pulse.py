import re, os, time, sqlite3, json, datetime, threading, sys, traceback
from pathlib import Path

import tempfile, hashlib

os.umask(0o077)
demo_mode = "--demo" in sys.argv
if demo_mode:
    import demo

    demo_dir = tempfile.TemporaryDirectory()
    home = cache = Path(demo_dir.name)
    demo.generate(home)
else:
    home = Path(os.getenv("CODEX_HOME", Path.home() / ".codex")).expanduser().resolve()
    profile = hashlib.sha256(str(home).encode()).hexdigest()[:16]
    cache = Path.home() / "Library/Caches/org.tokentracker.desktop" / profile
cache.mkdir(parents=True, exist_ok=True)
db = cache / "counts.sqlite"
week = 604800
state = dict(progress=0, missing=0, error="", ready=False)
active = "current"


def source():
    if not (home / "state_5.sqlite").is_file():
        raise RuntimeError(
            "No compatible Codex state found. Open Codex and run a local task, or try demo mode."
        )
    with sqlite3.connect(
        (home / "state_5.sqlite").as_uri() + "?mode=ro", uri=True
    ) as c:
        return c.execute(
            """select id,rollout_path,updated_at,coalesce(nullif(name,''),substr(title,1,110)),cwd,parent_thread_id
          from threads left join thread_spawn_edges on id=child_thread_id order by updated_at desc"""
        ).fetchall()


def setup(c):
    c.executescript(
        """pragma journal_mode=wal;
    create table if not exists files(id primary key,pos,ino,mtime,modern,last);
    create table if not exists events(k primary key,id,t,a,b,o,modern);
    create index if not exists bythread on events(id);
    create index if not exists bytime on events(t);
    create table if not exists attribution(k primary key,turn);
    create table if not exists quota(t,reset,pct);"""
    )


def stamp(s):
    return int(datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def readpart(c, i, p, st, old, budget):
    pos, ino, mtime, modern, last = old or (0, 0, 0, 0, None)
    if ino != st.st_ino or st.st_size < pos:
        c.execute("delete from events where id=?", (i,))
        pos, modern, last = 0, 0, None
    with open(p, "rb") as f:
        f.seek(pos)
        buf = f.read(budget)
        if buf and b"\n" not in buf and len(buf) >= budget:
            # Skip oversized non-usage records without loading attachments into memory.
            while buf and not buf.endswith(b"\n"):
                buf = f.readline(1024 * 1024)
            if buf:
                c.execute(
                    "replace into files values(?,?,?,?,?,?)",
                    (i, f.tell(), st.st_ino, st.st_mtime_ns, modern, last),
                )
            return budget
    end = buf.rfind(b"\n") + 1
    j = 0
    while True:
        j = buf.find(b'"token_', j, end)
        if j < 0:
            break
        start = buf.rfind(b"\n", 0, j) + 1
        j += 7
        if j - start > 220:
            continue
        stop = buf.find(b"\n", j, end)
        j = stop + 1
        if stop - start > 65536:
            continue
        try:
            r = json.loads(buf[start:stop])
            x = r["payload"]
            t = stamp(r["timestamp"])
            if r["type"] == "token_usage_record":
                if x.get("thread_id", i) != i:
                    continue
                u = x["usage"]
                key = x.get("response_id") or i + str(pos + start)
                if not modern:
                    c.execute("delete from events where id=?", (i,))
                    modern = 1
            elif r["type"] == "event_msg" and x.get("type") == "token_count":
                limits = x.get("rate_limits") or {}
                for slot in ("primary", "secondary"):
                    q = limits.get(slot) or {}
                    if (
                        limits.get("limit_id", "codex") == "codex"
                        and q.get("window_minutes") == 10080
                        and q.get("resets_at")
                    ):
                        c.execute(
                            "insert into quota values(?,?,?)",
                            (t, q["resets_at"], q.get("used_percent")),
                        )
                if modern or not x.get("info"):
                    continue
                info = x["info"]
                total = info["total_token_usage"]["total_tokens"]
                if total == last:
                    continue
                last = total
                u = info["last_token_usage"]
                key = i + str(pos + start)
            else:
                continue
            b = u.get("cached_input_tokens", 0)
            inserted = c.execute(
                "insert or ignore into events values(?,?,?,?,?,?,?)",
                (key, i, t, u["input_tokens"] - b, b, u["output_tokens"], modern),
            )
            if inserted.rowcount and modern and x.get("turn_id"):
                c.execute(
                    "insert or replace into attribution values(?,?)",
                    (key, x["turn_id"]),
                )
        except (ValueError, KeyError, TypeError):
            continue
    c.execute(
        "replace into files values(?,?,?,?,?,?)",
        (i, pos + end, st.st_ino, st.st_mtime_ns, modern, last),
    )
    return len(buf)


def windows(c, now):
    # Group second-level jitter in the server's projected reset. Ignore late
    # reports of an older window after a newer window has started.
    runs = []
    for t, end, pct in c.execute(
        "select t,reset,pct from quota where t<=? and reset>t order by t,reset", (now,)
    ):
        if not runs or end > runs[-1][1] + 120:
            start = t
            if runs and runs[-1][1] <= t:
                start = runs[-1][1]
            runs.append([start, end, t, pct])
        elif abs(end - runs[-1][1]) <= 120:
            runs[-1][2:] = [t, pct]
    if runs and now >= runs[-1][1]:
        runs.append([runs[-1][1], None, None, None])
    return runs


def periods(c, now):
    runs = windows(c, now)
    if not runs:
        return None, None, None
    a, end, t, pct = runs[-1]
    if not end:
        return runs[-2][0], a, None
    return runs[-2][0] if len(runs) > 1 else None, a, (t, end, pct)


def range_start(mode, now, cut, first):
    if mode == "current":
        return cut if cut is not None else now + 1
    if mode == "all":
        return first
    return now - {"hour": 3600, "day": 86400, "week": week, "month": 30 * 86400}[mode]


def scan():
    c = sqlite3.connect(db)
    setup(c)
    while True:
        try:
            rows = source()
            now = demo.END if demo_mode else time.time()
            previous, cut, q = periods(c, now)
            mode = active
            since = min(cut or now - 2 * week, range_start(mode, int(now), cut, 0))
            saved = dict((r[0], r[1:]) for r in c.execute("select * from files"))
            todo = []
            missing = size = left = 0
            for i, p, t, *_ in rows:
                if t < since:
                    continue
                if not p or not p.endswith(".jsonl"):
                    missing += 1
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    missing += 1
                    continue
                old = saved.get(i)
                size += st.st_size
                if old and old[:2] == (st.st_size, st.st_ino):
                    continue
                n = max(1, st.st_size - (old[0] if old else 0))
                left += n
                todo.append((n, i, p, st, old))
            state.update(
                progress=round(100 * (size - left) / max(size, 1), 2),
                missing=missing,
                ready=not todo,
                error="",
                pending=len(todo),
                mode=mode,
            )
            if not todo:
                if "--once" in sys.argv:
                    break
                time.sleep(8)
                continue
            budget = 16 * 1024 ** 2
            with c:
                for n, i, p, st, old in sorted(todo):
                    budget -= readpart(c, i, p, st, old, max(1024, budget))
                    if budget < 65536:
                        break
            time.sleep(0.6)
        except Exception as e:
            if "--once" in sys.argv:
                raise
            state.update(error=str(e), ready=False)
            traceback.print_exc()
            time.sleep(10)


if __name__ == "__main__" and "--once" in sys.argv:
    scan()
from bisect import bisect_right
from collections import defaultdict


def turns_db():
    return sqlite3.connect(
        (home / "thread_history_1.sqlite").as_uri() + "?mode=ro", uri=True
    )


def preview_input(text):
    # Remove interface-generated material before selecting and shortening prompts.
    text = re.sub(
        r"<send_user_message_question_reply\b[^>]*>.*?(?:</send_user_message_question_reply>|\Z)",
        "",
        text,
        flags=re.S | re.I,
    )
    if "# Files mentioned by the user:" in text and "## My request:" in text:
        text = text.rsplit("## My request:", 1)[1]
    text, n = re.subn(r"\[\$[^\]]+\]\([^\n]*?/SKILL\.md\)", "", text, flags=re.I)
    text = text.strip()
    if n and text.lower().strip(" .!") in ("start", "run", "go"):
        return ""
    return text


def preview(key):
    if not (home / "thread_history_1.sqlite").is_file():
        return dict(question="No local turn history", reply="Preview unavailable")
    with turns_db() as c:
        row = c.execute(
            "select thread_id,status from thread_turns where turn_id=? limit 1", (key,)
        ).fetchone()
        if not row:
            return dict(
                question="Input unavailable", reply="No matching task in local history."
            )
        i, status = row
        messages = c.execute(
            """select item_type,item_json from thread_items
            where thread_id=? and turn_id=? and item_type in ('userMessage','agentMessage')
            order by rollout_ordinal""",
            (i, key),
        )
        questions = []
        progress = answer = ""
        for kind, body in messages:
            x = json.loads(body)
            if kind == "userMessage":
                text = " ".join(
                    a.get("text", "")
                    for a in x.get("content", [])
                    if a.get("type") == "text"
                ).strip()
                text = preview_input(text)
                if text:
                    questions.append(text[:230] + ("…" if len(text) > 230 else ""))
            elif x.get("phase") == "final_answer":
                answer = x.get("text", "")
            elif x.get("phase") == "commentary":
                progress = x.get("text", "")
        text = (
            answer
            or progress
            or ("Working…" if status == "inProgress" else "No visible reply recorded.")
        )
        text = re.sub(
            r"!?\[([^\]]*)\]\([^\n]*?\)",
            lambda m: "" if m[0].startswith("!") else m[1],
            text,
        )
        text = re.sub(r"[*#`]", "", text)
        text = " ".join(text.split())
        text = " ".join(re.split(r"(?<=[.!?])\s+", text)[:3])
        question = (
            "\n".join(questions)
            if len(questions) <= 3
            else "\n".join([questions[0], "…"] + questions[-2:])
        )
        return dict(
            question=question or "No text input",
            reply=text[:320] + ("…" if len(text) > 320 else ""),
            label="Reply" if answer else "Last update",
        )


def data(mode):
    global active
    active = mode
    now = demo.END if demo_mode else int(time.time())
    with sqlite3.connect(db) as c:
        runs = windows(c, now)
        cuts = [r[0] for r in runs]
        cut = cuts[-1] if cuts else None
        q = [runs[-1][2], runs[-1][1], runs[-1][3]] if runs and runs[-1][1] else None
        end = now + 1
        first = c.execute("select min(t) from events").fetchone()[0] or now
        start = range_start(mode, now, cut, first)
        # Preserve response time for the overview. The task view reunites all
        # intervals with the same turn ID, including grouped child agents.
        steps = (
            60,
            120,
            300,
            600,
            900,
            1800,
            3600,
            7200,
            14400,
            21600,
            43200,
            86400,
            172800,
            604800,
        )
        step = next(
            (x for x in steps if now - start <= x * 48),
            max(604800, ((end - start) // (48 * 86400) + 1) * 86400),
        )
        rates = {}
        for j, r in enumerate(runs):
            stop = cuts[j + 1] if j + 1 < len(cuts) else now + 1
            if stop <= start or r[0] >= end or r[3] is None:
                continue
            total = c.execute(
                "select sum(a+b+o) from events where t>=? and t<?", (r[0], stop)
            ).fetchone()[0]
            if total:
                rates[j] = r[3] / total
        raw = c.execute(
            "select id,t,a,b,o,modern,turn from events left join attribution using(k) where t>=? and t<? order by t",
            (start, end),
        ).fetchall()
    meta = {
        i: [name or "Agent " + i[-6:], Path(folder).name, parent]
        for i, p, t, name, folder, parent in source()
    }
    lookup = defaultdict(list)
    tasks = {}
    grouped = {}
    has_history = (home / "thread_history_1.sqlite").is_file()
    if has_history:
        with turns_db() as c:
            for i, key, root, t, stop, status in c.execute(
                "select thread_id,turn_id,root_turn_id,started_at,completed_at,status from thread_turns where started_at is not null order by started_at,rollout_ordinal"
            ):
                lookup[i].append((t, key))
                tasks[key] = [root or key, t, stop, status, i]
    for i, t, a, b, o, modern, key in raw:
        if not key:
            turns = lookup[i]
            index = bisect_right(turns, (t, chr(0x10FFFF))) - 1
            if index >= 0:
                key = turns[index][1]
        if not key:
            key = "unknown-" + i
        tasks.setdefault(key, [key, t, None, "unknown", i])
        j = min((t - start) // step, max(0, (now - start - 1) // step))
        r = grouped.setdefault((i, key, j), [i, key, 0, 0, 0, 0, t, modern, 0, j])
        r[2] += a
        r[3] += b
        r[4] += o
        r[5] += 1
        r[6] = t
        r[7] = min(r[7], modern)
        rate = rates.get(bisect_right(cuts, t) - 1)
        if rate is None:
            r[8] = None
        elif r[8] is not None:
            r[8] += (a + b + o) * rate
    needed = set()
    keys = set()
    for i, *_ in grouped.values():
        while i and i in meta and i not in needed:
            needed.add(i)
            i = meta[i][2]
    for _, key, _ in grouped:
        keys.update([key, tasks[key][0]])
    return dict(
        demo=demo_mode,
        has_history=has_history,
        state=state.copy(),
        now=end - 1,
        clock=now,
        cut=cut,
        step=step,
        tasks={k: tasks[k] for k in keys if k in tasks},
        start=start,
        quota=q,
        events=list(grouped.values()),
        meta={i: meta[i] for i in needed},
    )


if __name__ == "__main__" and "--once" not in sys.argv:
    with sqlite3.connect(db) as c:
        setup(c)
    if demo_mode:
        sys.argv.append("--once")
        scan()
    else:
        threading.Thread(target=scan, daemon=True).start()
    for line in sys.stdin:
        try:
            mode = line.strip()
            result = preview(mode[2:]) if mode.startswith("p:") else data(mode)
            print(json.dumps(result, separators=(",", ":")), flush=True)
        except Exception as e:
            msg = (
                "Unsupported Codex database format. Check the compatibility notes in the README."
                if isinstance(e, sqlite3.Error)
                else str(e)
            )
            print(json.dumps({"error": msg}), flush=True)
