#!/usr/bin/env python3
"""Aggregate token usage & cost for an agent session (main + subagents).

Usage: session-cost.py <session>.jsonl [...]        per-source cost accounting
       session-cost.py --context <session>.jsonl [...]   context budget
       session-cost.py --context --budget 150000 <session>.jsonl
       session-cost.py --self-test

Cost accounting reads a Claude Code transcript, splitting main-loop from
subagent (sidechain) usage, and also picks up <session-dir>/subagents/
agent-*.jsonl when present. Prints per-source, per-model token sums, modeled
cost, and wall-clock span.

The context budget reads EITHER host's transcript — Claude Code or Codex — and
reports how large the window has grown, how fast it grows per request, and how
many requests remain before a chosen budget. It exists because input dominates
the bill: measured over two real sessions here, cache read + cache write were
92-94% of cost and output 6-8%, so context size is the cost, and the only lever
on it is how long a session is allowed to grow before it is reset.
"""
import json, sys, glob, os, itertools, re, tempfile, subprocess
from datetime import datetime, timezone

# $/MTok: input, output, cache_read, cache_write_5m, cache_write_1h
# Whole table re-read against the vendor pricing page on 2026-10-21. That pass added the
# 5.5 generation and corrected `claude-sonnet-5`, which carried Sonnet 4.6's rates — it
# had been overcharging every Sonnet 5 session by half since it was written.
# `claude-fable-5-2` added 2026-11-11 from the same page — the vendor's platform docs at
# `about-claude/pricing`, named without its URL because `gates/check-endpoints.py` forbids a
# shipped file from carrying one. Its "Model pricing" table
# reads base input / 5m cache writes / 1h cache writes / cache hits / output — NOT this
# tuple's order, so the row is reordered rather than copied across. The generation's cache
# hit is 0.025x base input, which is why it reads cheaper per cached token than Opus 5.5 on
# a dearer model. The page prices Mythos 5.2 identically; no Mythos row past `claude-mythos-5`
# is carried here, so a Mythos session reports unpriced rather than at a guessed rate.
# The 5.6 rows were added 2026-12-24 from the same page, at the 5.5 rates.
PRICES = {
    "claude-fable-5":  (10.0, 50.0, 1.00, 12.50, 20.0),
    "claude-fable-5-2": (8.0, 40.0, 0.20, 10.0, 16.0),
    "claude-fable-5-1": (10.0, 50.0, 0.25, 12.50, 20.0),
    "claude-mythos-5": (10.0, 50.0, 1.00, 12.50, 20.0),
    "claude-opus-5-6": (4.0, 20.0, 0.20, 5.0, 8.0),
    "claude-opus-5-5": (4.0, 20.0, 0.20, 5.0, 8.0),
    "claude-opus-5":   (5.0, 25.0, 0.50, 6.25, 10.0),
    "claude-opus-4-8": (5.0, 25.0, 0.50, 6.25, 10.0),
    "claude-opus-4-7": (5.0, 25.0, 0.50, 6.25, 10.0),
    "claude-opus-4-6": (5.0, 25.0, 0.50, 6.25, 10.0),
    "claude-sonnet-5-6": (2.0, 10.0, 0.10, 2.50, 4.0),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.50, 4.0),
    "claude-sonnet-5": (2.0, 10.0, 0.20, 2.50, 4.0),
    "claude-sonnet-4-6": (3.0, 15.0, 0.30, 3.75, 6.0),
    # Haiku 5.5 is the short-prompt rate; see TIERED below.
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125, 0.20),
    "claude-haiku-4-5": (1.0, 5.0, 0.10, 1.25, 2.0),
}

# Models the vendor bills at two rates by PROMPT length. A session total cannot say which
# of its requests crossed the threshold — the per-request sizes are gone by the time the
# transcript is aggregated — so the table holds the lower rate and the report says, by
# name, that the figure is a floor. Silently picking either rate would print a plausible
# number that is wrong in a direction nobody could see.
TIERED = {
    "claude-haiku-5-5": "prompts over 100k tokens bill at 5x — this figure is a floor",
}

def price_key(model):
    """The PRICES key this model bills under, or None. See price_for for the rule."""
    if model in PRICES:
        return model
    for k in PRICES:
        if model.startswith(k) and re.fullmatch(r"-\d{8}", model[len(k):]):
            return k
    return None


def price_for(model):
    """An exact id, or that same id carrying a release-date suffix. Nothing else.

    This matched any prefix until 2026-10-21, which was wrong in the one direction that
    cannot be noticed: a generation's id is a PREFIX of the next one, so `claude-opus-5-5`
    priced itself at `claude-opus-5` rates and printed a plausible number. An unknown
    model now returns None, which the report prints as `?` and collects under `unpriced`
    — visibly missing beats quietly wrong. The accepted tail is the vendor's dated
    spelling (`claude-haiku-4-5-20251001`), which is the same model at the same price."""
    key = price_key(model)
    return PRICES[key] if key else None

def moment(ts):
    """A transcript timestamp as an aware datetime, or None if it is not one.

    Parsed here rather than compared as text: `min`/`max` over ISO STRINGS order by
    code point, which is chronological only while every stamp carries the same zone
    spelling. One `+09:00` stamp beside a `Z` one and the span came out negative —
    printed as a wall-clock figure, with nothing in the output saying it was wrong."""
    if not isinstance(ts, str):
        return None
    try:
        parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


# The usage keys this report reads. The vendor calls the transcript format internal and liable to
# change between versions, so a usage object carrying none of them is a moved format, not a free
# request: it is counted and named with the host version. A key added beside these is no alarm.
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens",
              "cache_creation")


def scan(path):
    """-> {(scope, model): {in,out,cr,cw5,cw1,turns}}, (t_min, t_max), {scope: agent_ids}, drift

    `drift` is what the totals leave out: `unread`, the responses whose usage object carries none
    of USAGE_KEYS, `versions`, the host versions those records name, and `bad_lines`, the lines
    that are not JSON.

    A single API response is written to the transcript several times as it
    streams, each line carrying output_tokens *so far* (e.g. 2, 2, 2, 540).
    Keep the record with the LARGEST output_tokens per message id: keeping the
    first one instead under-reports subagent output by ~95%, because sidechain
    messages get snapshotted far more often than main-loop ones do.
    """
    best, tmin, tmax = {}, None, None
    agents = {"main": set(), "sub": set()}
    drift = {"unread": 0, "versions": set(), "bad_lines": 0}
    anonymous = itertools.count()
    try:
        handle = open(path, errors="replace")
    except OSError as exc:
        print(f"session-cost: cannot read {path}: {exc}", file=sys.stderr)
        return {}, (None, None), agents, drift
    with handle:
        for line in handle:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                drift["bad_lines"] += 1
                continue
            if not isinstance(d, dict):
                drift["bad_lines"] += 1
                continue
            at = moment(d.get("timestamp"))
            if at is not None:
                tmin = at if tmin is None else min(tmin, at)
                tmax = at if tmax is None else max(tmax, at)
            m = d.get("message") or {}
            u, model = m.get("usage"), m.get("model")
            if not isinstance(u, dict) or not isinstance(model, str) or model == "<synthetic>":
                continue
            scope = "sub" if d.get("isSidechain") else "main"
            if d.get("agentId"):
                agents[scope].add(d["agentId"])
            # De-duplication is what an id BUYS. A record carrying neither id is not a
            # second snapshot of the one before it, so keying them all as (scope, None)
            # kept the largest and discarded the rest — every such response after the
            # first vanished from the totals. Today's transcripts always carry one
            # (0 of 9,749 usage records lacked both), so this is the shape that stops
            # a quiet under-count if that ever stops being true.
            ident = m.get("id") or d.get("requestId")
            key = (scope, ident if ident else f"anonymous-{next(anonymous)}")
            prev = best.get(key)
            if prev is None or u.get("output_tokens", 0) > prev[1].get("output_tokens", 0):
                best[key] = (model, u, d.get("version"))

    agg = {}
    for (scope, _), (model, u, version) in best.items():
        if not any(k in u for k in USAGE_KEYS):
            drift["unread"] += 1
            drift["versions"].add(version if isinstance(version, str) and version else None)
        a = agg.setdefault((scope, model), dict(inp=0, out=0, cr=0, cw5=0, cw1=0, turns=0))
        a["inp"] += u.get("input_tokens", 0)
        a["out"] += u.get("output_tokens", 0)
        a["cr"]  += u.get("cache_read_input_tokens", 0)
        cc = u.get("cache_creation") or {}
        if cc:
            a["cw5"] += cc.get("ephemeral_5m_input_tokens", 0)
            a["cw1"] += cc.get("ephemeral_1h_input_tokens", 0)
        else:
            a["cw5"] += u.get("cache_creation_input_tokens", 0)
        a["turns"] += 1
    return agg, (tmin, tmax), agents, drift

def cost(model, a):
    p = price_for(model)
    if not p:
        return None
    i, o, cr, cw5, cw1 = p
    return (a["inp"]*i + a["out"]*o + a["cr"]*cr + a["cw5"]*cw5 + a["cw1"]*cw1) / 1e6

def fmt(n):
    return f"{n/1000:,.0f}k" if n >= 1000 else str(n)

def report(session_path):
    # README names this one of the two things a user runs directly, so a mistyped path is
    # an ordinary event and deserves a sentence rather than a FileNotFoundError traceback.
    if not os.path.isfile(session_path):
        print(f"session-cost: not a readable transcript file: {session_path}", file=sys.stderr)
        return 1
    base = session_path[:-6] if session_path.endswith(".jsonl") else session_path
    sources = [(None, session_path)]
    sources += [(os.path.basename(f)[:-6], f)
                for f in sorted(glob.glob(os.path.join(base, "subagents", "*.jsonl")))]
    print(f"\n=== {os.path.basename(session_path)} ===")
    grand, unpriced, tiered_seen = 0.0, [], set()
    hdr = (f"{'source':<38}{'model':<22}{'turns':>6}{'input':>9}{'output':>9}"
           f"{'cache_rd':>10}{'cache_wr':>10}{'cost$':>9}")
    print(hdr); print("-" * len(hdr))
    span_min = span_max = None
    unread, versions, bad_lines = 0, set(), 0
    for label, path in sources:
        agg, (tmin, tmax), agents, drift = scan(path)
        unread += drift["unread"]
        versions |= drift["versions"]
        bad_lines += drift["bad_lines"]
        if tmin:
            span_min = min(span_min or tmin, tmin); span_max = max(span_max or tmax, tmax)
        for (scope, model), a in sorted(agg.items()):
            if label is not None:
                name = label
            elif scope == "sub":
                n = len(agents["sub"])
                name = f"subagents (n={n})" if n else "subagents"
            else:
                name = "main"
            c = cost(model, a)
            cs = f"{c:9.2f}" if c is not None else "        ?"
            if c is not None and price_key(model) in TIERED:
                tiered_seen.add(price_key(model))
            if c is None:
                unpriced.append(model)
            else:
                grand += c
            print(f"{name:<38}{model:<22}{a['turns']:>6}{fmt(a['inp']):>9}{fmt(a['out']):>9}"
                  f"{fmt(a['cr']):>10}{fmt(a['cw5']+a['cw1']):>10}{cs}")
    if span_min:
        mins = (span_max - span_min).total_seconds() / 60
        print(f"\nwall clock: {mins:,.1f} min   |   modeled total cost: ${grand:,.2f}")
    else:
        print(f"\nwall clock: no usable timestamps   |   modeled total cost: ${grand:,.2f}")
    if unpriced:
        print(f"WARN unpriced models: {set(unpriced)}")
    if unread:
        named = sorted(v for v in versions if v)
        writer = ", ".join(f"Claude Code {v}" for v in named) + (", " if named and None in versions else "")
        writer += "a record naming no host version" if None in versions else ""
        print(f"WARN {unread} response(s) carry a usage object with none of the keys this report reads "
              f"({', '.join(USAGE_KEYS)}), written by {writer}: the transcript format has moved, and the "
              f"totals above count them as zero")
    if bad_lines:
        print(f"WARN {bad_lines} line(s) are not a JSON record and were skipped")
    for key in sorted(tiered_seen):
        print(f"NOTE {key}: {TIERED[key]}")
    return 0

# ── context budget ────────────────────────────────────────────────────────────
# Both hosts write a transcript that already carries the window size per request,
# so "how full is the context" needs no host API and no hook — only a reader per
# format. That is what keeps this host-agnostic: the hosts differ in how they
# notify, not in what they record.

# Default budget, derived on CLAUDE sessions only: cost per request falls ~4x
# from the 867k auto-compact point to 200k, and the remaining gain to the
# cost-theoretic optimum (~65k) buys a compaction every ~32 requests at 2-3
# minutes each. The measurements behind that, and the rule for choosing a reset
# MECHANISM once a budget is reached, live in guides/cli-multi-model-workflow.md
# ("Context Budget And Reset"); this constant is only its executable default.
#
# The DERIVATION transfers to Codex and the VALUE does not. Growth rate is a
# property of the work, not the host — ~2,400 tok/request over 1,075 sessions of
# 50+ requests, the hosts within 7% (re-measured 2026-08-16; the guide's Evidence
# Base carries the figures) — so the reasoning is shared. But the Codex sessions measured ran a 258,400-token
# window (a later CLI/model pair records 353,400 — the transcript carries it, this
# file never assumes it) and compact at ~95% of it, which puts this default at
# ~77% of that whole context and only just below the point the host would have
# reset anyway: nearly the whole saving Claude gets here is unavailable there. So
# the default is applied to CLAUDE transcripts only; a Codex transcript without an
# explicit --budget gets the window share and no "requests left", because a
# figure against a threshold this file itself calls inapplicable is not a figure.
DEFAULT_BUDGET = 200_000


def detect_host(path):
    """-> 'claude' | 'codex' | None, from the first record that can only be one.

    Sniffed rather than inferred from the path: a transcript copied out of its
    home directory is still readable, and a wrong guess would silently report
    another host's numbers.
    """
    with open(path, errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("type") == "event_msg" or d.get("type") == "session_meta":
                return "codex"
            if "message" in d or d.get("type") in ("user", "assistant", "system"):
                return "claude"
    return None


def context_series(path):
    """-> (host, [ctx per request], [compaction, ...], window or None)

    The two hosts mean different things by `input_tokens`, and conflating them
    understates Claude by the whole cached prefix:
      Claude  — input_tokens is only the UNCACHED remainder, so the request's
                context is input + cache_read + cache_creation.
      Codex   — input_tokens is the whole input and cached_input_tokens is a
                subset of it (verified: total_tokens == input + output), so the
                context is input_tokens alone.

    Claude only: subagents run in their own windows, so sidechain records are
    excluded — including them would report a number no single agent ever held.
    """
    host = detect_host(path)
    series, compactions, window = [], [], None
    if host == "claude":
        best = {}
        order = []
        for line in open(path, errors="replace"):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("subtype") == "compact_boundary":
                cm = d.get("compactMetadata") or {}
                compactions.append({"pre": cm.get("preTokens", 0),
                                    "post": cm.get("postTokens", 0),
                                    "at": len(best)})
                continue
            if d.get("isSidechain"):
                continue
            m = d.get("message") or {}
            u = m.get("usage")
            if not u or m.get("model") in (None, "<synthetic>"):
                continue
            cc = u.get("cache_creation") or {}
            cw = (cc.get("ephemeral_5m_input_tokens", 0) + cc.get("ephemeral_1h_input_tokens", 0)
                  if cc else u.get("cache_creation_input_tokens", 0))
            ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + cw
            # Same streaming-snapshot problem the cost scan documents: one response
            # is written many times. Keep the largest per message id.
            mid = m.get("id") or d.get("requestId")
            if mid not in best:
                order.append(mid)
            best[mid] = max(best.get(mid, 0), ctx)
        series = [best[k] for k in order]
    elif host == "codex":
        for line in open(path, errors="replace"):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            p = d.get("payload") or {}
            if p.get("type") == "context_compacted":
                compactions.append({"pre": 0, "post": 0, "at": len(series)})
                continue
            if p.get("type") != "token_count":
                continue
            info = p.get("info") or {}
            window = info.get("model_context_window") or window
            last = info.get("last_token_usage") or {}
            if last.get("input_tokens"):
                series.append(last["input_tokens"])
    return host, series, compactions, window


def growth_rate(series, compactions):
    """-> (tokens per request, segment count) or (None, 0).

    Measured per compaction segment and reduced by median. A single rate over
    the whole session would be meaningless: each compaction drops the context
    back to near zero, so the raw first-to-last delta describes the reset, not
    the growth. Segments shorter than two requests carry no rate.
    """
    bounds = [c["at"] for c in compactions]
    segments, start = [], 0
    for b in bounds + [len(series)]:
        if b > start:
            segments.append(series[start:b])
        start = b
    # Per INTERVAL, not per sample: n samples span n-1 requests, so [100, 200] is
    # 100 tokens per request, not 50 — the divisor by n under-reported growth by
    # 1/n and over-reported the requests left against a budget.
    rates = [(max(s) - min(s)) / (len(s) - 1) for s in segments if len(s) >= 2]
    if not rates:
        return None, 0
    rates.sort()
    return rates[len(rates) // 2], len(segments)


def context_report(path, budget=None):
    """Print the budget view. Returns False when the transcript yielded nothing.

    `budget=None` means "the default where one applies": DEFAULT_BUDGET on a Claude
    transcript, nothing on a Codex one (see the note above the constant).
    """
    # The same sentence the cost mode gives a mistyped path; without it a missing or
    # directory path reached open() in detect_host and left a traceback.
    if not os.path.isfile(path):
        print(f"session-cost: not a readable transcript file: {path}", file=sys.stderr)
        return False
    try:
        host, series, compactions, window = context_series(path)
    except OSError as exc:
        # isfile() is true of a file this account cannot open (mode 000, another
        # owner); the open() then raised PermissionError past the sentence above.
        print(f"session-cost: not a readable transcript file: {path} ({exc.strerror})",
              file=sys.stderr)
        return False
    print(f"\n=== {os.path.basename(path)} ===  [{host or 'unrecognized'}]")
    if not series:
        # An empty series satisfies every threshold, so it is reported as a
        # failure to read rather than as a session that is comfortably small.
        print("no per-request token records found — nothing measured")
        return False
    now = series[-1]
    peak = max(series)
    rate, nseg = growth_rate(series, compactions)
    print(f"{'requests':<20}{len(series):>12,}")
    print(f"{'context now':<20}{now:>12,} tok")
    print(f"{'peak':<20}{peak:>12,} tok")
    if window:
        print(f"{'window':<20}{window:>12,} tok  ({100*now/window:.0f}% full)")
    else:
        # Claude Code does not record the window; the observed auto-compact point
        # is the honest substitute. Hardcoding a model's window would drift.
        obs = max((c["pre"] for c in compactions), default=0)
        shown = f"{obs:,} tok observed" if obs else "not recorded"
        print(f"{'window':<20}{'—':>12}  (auto-compact: {shown})")
    if compactions:
        pres = [c["pre"] for c in compactions if c["pre"]]
        detail = f"  (pre {fmt(sum(pres)//len(pres))} -> post "\
                 f"{fmt(sum(c['post'] for c in compactions)//len(compactions))})" if pres else ""
        print(f"{'compactions':<20}{len(compactions):>12,}{detail}")
    if rate:
        print(f"{'growth':<20}{rate:>12,.0f} tok/request  (median of {nseg} segment(s))")
    if budget is None and host == "claude":
        budget = DEFAULT_BUDGET
    if budget is None:
        print(f"{'budget':<20}{'—':>12}  (no default transfers to this host; pass --budget N)")
    elif now >= budget:
        print(f"{'budget ' + f'{budget:,}':<20}{'PAST':>12} by {now - budget:,} tok")
    elif rate:
        print(f"{'budget ' + f'{budget:,}':<20}{int((budget - now) / rate):>12,} requests left")
    else:
        print(f"{'budget ' + f'{budget:,}':<20}{budget - now:>12,} tok left")
    return True


# ── self-test ─────────────────────────────────────────────────────────────────

def _self_test():
    """Plant a known transcript of each format and require the derived numbers.

    Every case states the wrong answer it rules out, because a reader that
    silently picks the wrong field still prints a plausible number.
    """
    failures = []

    def check(name, got, want):
        ok = got == want
        # A failure goes to stderr too: the umbrella runs this quietly and shows stderr alone.
        print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f"  got {got!r} want {want!r}"),
              file=sys.stdout if ok else sys.stderr)
        if not ok:
            failures.append(name)

    # Price lookup, which had no control at all while it silently priced one generation
    # at the previous one's rates. The first case is the defect; the rest fence the rule.
    # Two halves of the same rule. Once a generation HAS a row the first case can only
    # ask that the rows differ; the second keeps the original defect reachable by naming
    # a generation the table does not carry, where the old prefix rule billed a neighbour.
    check("a generation bills at its own rate, not the previous generation's",
          price_for("claude-opus-5-5") != price_for("claude-opus-5"), True)
    check("a generation the table does not carry is unpriced, not billed at a neighbour",
          price_for("claude-opus-5-9"), None)
    check("an exact id is priced", price_for("claude-opus-5"), PRICES["claude-opus-5"])
    check("a dated spelling is the same model at the same price",
          price_for("claude-haiku-4-5-20251001"), PRICES["claude-haiku-4-5"])
    check("a longer number is not a dated suffix", price_for("claude-opus-50"), None)
    check("an unknown family is unpriced rather than guessed",
          price_for("gpt-6.1-sol"), None)
    check("the price table is not empty, so the cases above judge something",
          len(PRICES) > 0, True)

    def write(dirpath, name, records):
        p = os.path.join(dirpath, name)
        with open(p, "w", encoding="utf-8") as fh:
            for r in records:
                fh.write(json.dumps(r) + "\n")
        return p

    with tempfile.TemporaryDirectory() as td:
        # A version-specific cache rate must reach the public report without
        # changing the older model's rate. Run the real CLI/scan/cost path.
        for model, expected in (("claude-fable-5-2", "$0.20"),
                                ("claude-fable-5-1", "$0.25"),
                                ("claude-fable-5", "$1.00")):
            transcript = write(td, model + ".jsonl", [
                {"type": "assistant", "message": {
                    "id": "cache-price", "model": model,
                    "usage": {"cache_read_input_tokens": 1_000_000}}},
            ])
            result = subprocess.run(
                [sys.executable, os.path.abspath(__file__), transcript],
                capture_output=True, text=True)
            check(model + " cache price reaches the report",
                  (result.returncode,
                   "modeled total cost: " + expected in result.stdout),
                  (0, True))

        # A usage key the vendor renames reads as zero. The report names how many responses it
        # could not read and the host version that wrote them; a key added beside the known ones
        # is no alarm; a line that is not JSON is counted, not skipped in silence.
        def cost_report(name, records, raw=""):
            path = write(td, name, records)
            if raw:
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(raw)
            done = subprocess.run([sys.executable, os.path.abspath(__file__), path], capture_output=True, text=True)
            return done.returncode, done.stdout
        moved = [{"type": "assistant", "version": "9.9.9-planted", "message": {
            "id": f"moved-{n}", "model": "claude-opus-5", "usage": {"inputTokens": 10, "outputTokens": 5}}}
            for n in range(2)]
        code, out = cost_report("moved.jsonl", moved)
        check("a renamed usage key is reported by count and host version",
              (code, "WARN 2 response(s) carry a usage object with none of the keys" in out, "9.9.9-planted" in out),
              (0, True, True))
        code, out = cost_report("added.jsonl", [{"type": "assistant", "version": "9.9.9-planted", "message": {
            "id": "added", "model": "claude-opus-5",
            "usage": {"input_tokens": 10, "output_tokens": 5, "planted_new_key": 3}}}])
        check("a usage key added beside the known ones raises nothing", (code, "WARN" in out), (0, False))
        code, out = cost_report("bad-line.jsonl", moved[:0] + [{"type": "assistant", "message": {
            "id": "fine", "model": "claude-opus-5", "usage": {"input_tokens": 10}}}], raw="{not json\n")
        check("a line that is not JSON is counted", (code, "WARN 1 line(s) are not a JSON record" in out),
              (0, True))

        # Claude: two requests. The first is written twice as it streams, the
        # second is a sidechain that must not be counted.
        claude = write(td, "claude.jsonl", [
            {"type": "assistant", "message": {"id": "m1", "model": "claude-opus-5",
             "usage": {"input_tokens": 10, "cache_read_input_tokens": 1000,
                       "cache_creation": {"ephemeral_1h_input_tokens": 90}}}},
            {"type": "assistant", "message": {"id": "m1", "model": "claude-opus-5",
             "usage": {"input_tokens": 10, "cache_read_input_tokens": 4000,
                       "cache_creation": {"ephemeral_1h_input_tokens": 90}}}},
            {"type": "assistant", "isSidechain": True, "message": {"id": "s1",
             "model": "claude-haiku-4-5", "usage": {"input_tokens": 999999,
                                                    "cache_read_input_tokens": 0}}},
            {"type": "assistant", "message": {"id": "m2", "model": "claude-opus-5",
             "usage": {"input_tokens": 10, "cache_read_input_tokens": 6000,
                       "cache_creation": {"ephemeral_1h_input_tokens": 90}}}},
        ])
        host, series, comps, window = context_series(claude)
        check("claude transcript is recognized", host, "claude")
        # 10+4000+90: the largest snapshot, and the cached prefix included. Rules
        # out both reading input_tokens alone (10) and keeping the first snapshot.
        check("claude context sums input + cache_read + cache_creation", series[0], 4100)
        check("claude keeps the largest streaming snapshot", len(series), 2)
        check("claude excludes sidechain requests", max(series), 6100)
        check("claude records no window of its own", window, None)

        # Codex: input_tokens is already the whole input, and cached is a subset.
        codex = write(td, "codex.jsonl", [
            {"type": "session_meta", "payload": {"id": "x"}},
            {"type": "event_msg", "payload": {"type": "token_count", "info": {
                "last_token_usage": {"input_tokens": 5000, "cached_input_tokens": 4000,
                                     "output_tokens": 100},
                "model_context_window": 258400}}},
            {"type": "event_msg", "payload": {"type": "token_count", "info": {
                "last_token_usage": {"input_tokens": 9000, "cached_input_tokens": 8000,
                                     "output_tokens": 100},
                "model_context_window": 258400}}},
        ])
        host, series, comps, window = context_series(codex)
        check("codex transcript is recognized", host, "codex")
        # Rules out adding cached_input_tokens on top, which would report 9000.
        check("codex context is input_tokens alone", series[0], 5000)
        check("codex window comes from the transcript", window, 258400)
        # The Claude-derived default budget is not applied to a Codex transcript: the
        # report says no default transfers rather than counting requests against a
        # threshold the note above DEFAULT_BUDGET calls inapplicable there.
        import io, contextlib
        def report_text(path, budget=None):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                context_report(path, budget)
            return out.getvalue()
        check("no default budget on a codex transcript",
              "no default transfers to this host" in report_text(codex), True)
        check("the default budget still applies to a claude transcript",
              "budget 200,000" in report_text(claude), True)
        check("an explicit budget applies to codex",
              "budget 150,000" in report_text(codex, 150_000), True)

        # Growth is per segment: a compaction resets the context, so a whole-session
        # delta would report the reset instead of the growth.
        series = [100, 200, 300, 400]
        check("growth over one segment", growth_rate(series, [])[0], 100.0)
        # 100->400 then 100->900. Raw last-minus-first would be (900-100)/7 ≈ 114,
        # which reads the reset as growth; per segment it is median(100, 266.7). An
        # even segment count takes the upper of the two, so this also pins which
        # median an even split returns.
        two = [100, 200, 300, 400, 100, 400, 700, 900]
        check("growth ignores the compaction reset",
              growth_rate(two, [{"at": 4, "pre": 400, "post": 100}])[0], 800 / 3)
        check("a segment shorter than two requests carries no rate",
              growth_rate([500], [])[0], None)

        # A transcript with no usage records must not read as a small context.
        empty = write(td, "empty.jsonl", [{"type": "assistant", "message": {"id": "e"}}])
        check("an unmeasurable transcript reports failure, not zero",
              context_report(empty), False)

    print("\nself-test: " + (f"{len(failures)} FAILED" if failures else "all passed"),
          file=sys.stderr if failures else sys.stdout)
    return 1 if failures else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--self-test" in args:
        sys.exit(_self_test())
    budget = None
    if "--budget" in args:
        i = args.index("--budget")
        # A missing or non-numeric value is an ordinary typo and gets a sentence, not
        # an IndexError or ValueError traceback.
        if i + 1 >= len(args) or not args[i + 1].isdigit() or int(args[i + 1]) <= 0:
            sys.exit("session-cost: --budget takes a positive whole number of tokens, "
                     "e.g. --budget 150000")
        budget = int(args[i + 1])
        del args[i:i + 2]
    if "--context" in args:
        args.remove("--context")
        if not args:
            sys.exit(__doc__)
        ok = [context_report(p, budget) for p in args]
        sys.exit(0 if all(ok) else 1)
    if not args:
        sys.exit(__doc__)
    sys.exit(max(report(p) for p in args))
