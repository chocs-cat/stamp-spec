# Decisions

Settled questions, so they aren't reopened by accident. Each entry says what
was decided and why, and is cited from the docs as `(DEC-n)`.

- Add new entries at the end, numbered one past the greatest existing ID,
  with the month they were settled.
- To change one, discuss it first, then edit the entry in place (don't delete
  it): say what replaced it, when, and why, and update every doc that cites
  it. Never give a changed decision a new ID.

## DEC-1: The name "Stamp" (2026-10)

The convention is called Stamp, after the file it puts in a repository, and
the repository `stamp-spec`. "Stamps" and descriptive names ("agent
migrations") were ruled out: the singular is what the file is already called,
and the `-spec` suffix keeps the repository apart from the many projects
named "stamp".

## DEC-2: MIT for the spec and any reference code (2026-10)

One license covers the spec's text and a future reference reader. CC BY 4.0,
the usual license for prose specifications, was ruled out because it would
need a second license once code joins the repository; MIT already lets anyone
copy and adapt the text.

## DEC-3: `level`, not `version`, and bare migration numbers (2026-10)

A stamp records a `level`: the highest migration number reviewed. `version`,
which repo-setup's stamps used first, was ruled out because these numbers are
not release versions, and a system often releases without adding a
migration. For the same reason migrations are named by bare number (`## 3:`
headings, `deferred = [2]`, `3 = "…"` in `[declined]`, "migration 3" in
prose), not repo-setup's `v3`: the `v` read as a version beside the system's
own release numbers. TOML reads `[declined]` keys as text, so they are written in
plain decimal and readers compare them as integers; a typed table per
declined migration was ruled out as three lines where one does.

*Where:* SPEC.md §2, §3.2.

## DEC-4: A system's own keys go in a table named after it (2026-10)

The spec owns every top-level key and the `[declined]` table; a system keeps
its own data under `[<system>]` (`[repo-setup]`, `[repo-setup.declined]`).
Top-level system keys with a reserved list were ruled out: settling this
before 1.0 is the cheapest moment, and with separate homes neither the spec
nor a system can collide with the other as both change.

*Where:* SPEC.md §3.2, §3.3.

## DEC-5: Bare system names, with `source` to detect clashes (2026-10)

Stamps are `.agents/<system>.toml` with a bare name, and both the stamp and
the migrations file carry the system's `source` URL. An applying skill that
meets a same-named stamp with another source stops; a reader matches stamps
to installed systems by source. A system's former addresses count as its own
(DEC-8). Publisher-qualified file names were ruled out as long and fragile (a
fork or a change of owner renames every stamp), and bare names alone as
letting a clash go unnoticed.

*Where:* SPEC.md §3.4, §4.2.

## DEC-6: One system per change (2026-10)

An applying skill updates only its own system's stamp and lands its own
change. A migration that needs another system's says so in **Requires**
(`relay 2`), checked against that system's stamp; a tool that updates every
system runs them one after another. Batching several systems into one change
was ruled out: it is harder to review, and one bad migration would block the
others.

*Where:* SPEC.md §4.3, §5.

## DEC-7: Detect is prose only (2026-10)

**Detect** is written for an agent; migrations carry no detection scripts.
Readers decide whether a repository is behind from levels alone, and Detect
is read only during an update, where an agent is present. Optional or
required scripts were ruled out: they would have dashboards run a system's
code inside repositories, and many changes are hard to check mechanically.

*Where:* SPEC.md §4.3, §6.

## DEC-8: A system lists its former addresses (2026-12)

A system that moves lists the addresses it was published from before in its
migrations file, as `former_sources`, and a stamp that names one of them is
still its own. Without this, a move (relay's from `johnfoland/relay` to
`chocs-cat/relay`, for example) made the system stop on every stamp it had
already written, and readers report a clash with no second system. This
completes DEC-5: a change of owner renames no stamp and strands none.
Rewriting a stamp's `source` is an ordinary migration the owner can defer or
decline, because copies of the system from before the move stop on the
rewritten stamp. Keeping the old URL forever as an opaque identifier was ruled
out because every new stamp would name an address the system has left, and
listing former addresses in each stamp because every repository would need a
change before anything worked. Both format versions stay `1`: the key is
optional, and existing files read as before.

*Where:* SPEC.md §3.4, §4.2, §5, §6.

## DEC-9: A baseline migration has no fields (2026-12)

Migration 1 may be a baseline, which has nothing to apply. It carries no
**Detect** or **Apply**, only prose; every other migration needs both.
Requiring them there too was ruled out because they would hold filler
("always present", "nothing to apply").

*Where:* SPEC.md §4.3.

## DEC-10: The validator is Python, run from this repository's tags (2026-12)

`stamp-check` checks migrations files and stamps against the spec. It is one
Python file that needs only the standard library, which reads TOML, and it is
run with `uvx` from a release tag, so its version is the spec's. Node was
ruled out because it would need a TOML dependency, a package registry because
it adds an account and a publishing job, and copying the file into each
plugin because copies drift from the spec. It is tested against relay and
repokit at pinned commits: following their latest would let a change there
fail this repository's required check. It judges only what is deterministic,
never whether **Detect** or **Apply** is well written.

*Where:* README.md, *Using it*; `src/stamp_check.py`; `tests/plugins.toml`.
