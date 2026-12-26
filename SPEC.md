# Stamp

**Version 0.2.0** (draft) <!-- x-release-please-version -->

A convention for agent skills that write files into repositories and change
what they write over time: how a repository records which of a skill's
changes it has reviewed, and how the skill describes those changes so an
agent can bring the repository up to date.

The key words MUST, SHOULD, and MAY are used as in RFC 2119.

## 1. The problem

A skill that sets up a repository (a scaffolder, a workflow like a
planner/executor setup, an instructions layout) keeps improving after it has
run. Repositories set up by an earlier version don't get those improvements.
Running the skill again either redoes everything, overwriting choices the
repository made, or does nothing, because the files already exist. Neither
the repository nor the skill records what was applied, what the owner put
off, or what they turned down.

This spec gives each side one file:

- the **stamp**, in the repository: where it stands against the skill;
- the **migrations file**, in the skill: what changed, how to tell whether a
  repository already has it, and how to apply it.

An agent reads both, offers the owner what is new, applies what they pick,
and moves the stamp. A tool that lists projects reads the stamps and the
migrations files to show which repositories are behind.

## 2. Terms

- **System:** a skill, or a set of skills shipped together (a plugin), that
  writes files into repositories. It has a **name** and a **source**, the
  URL of the repository it is published from. A plugin with several skills
  is one system, named after the plugin.
- **Migration:** one change to what a system puts in a repository that
  repositories set up earlier may want. Migrations are numbered from 1, in
  the order they were written, with no gaps; a number is never reused.
  Migrations are named by their bare number ("migration 3"), never with a
  `v`, so they are not mistaken for release versions.
- **Level:** a migration number. A system's **current level** is its highest
  migration number. A repository's level is the highest number it has been
  reviewed against.
- **Applying skill:** the skill in a system that reads the stamp and applies
  migrations (an update or setup skill).
- **Reader:** any tool that reads stamps without applying anything (a
  project dashboard, an audit command).

A level is not a release version. A system may release often without adding
a migration: a change to how a skill runs, or to its wording, needs nothing
from existing repositories. A migration is only for a change those
repositories should pick up.

## 3. The stamp

### 3.1 Location

A stamp is `.agents/<system>.toml` at the repository root, committed with the
repository. One file per system, so systems never edit each other's stamps.

A file in `.agents/` is a stamp when it is TOML and has an integer `stamp`
key; readers MUST ignore other files there.

### 3.2 Keys

```toml
# Written by the repo-setup skill, which reads it on later runs to offer only
# what changed since. Edit `deferred` or `declined` by hand to change what it
# offers.
stamp = 1
source = "https://github.com/johnfoland/repo-setup"
level = 4
deferred = [2]

[declined]
3 = "CI here runs on every path on purpose"

[repo-setup]
pieces = ["check", "ci", "roadmap"]

[repo-setup.declined]
dependabot = "updates are batched by hand"
```

Every top-level key, and the `[declined]` table, belongs to this spec:

- `stamp` (integer, required): the stamp format version. This document
  defines `1`.
- `source` (string, required): the system's source, as its migrations file
  gives it (§4.2) when the stamp is written. It tells two systems with the
  same name apart, and stays valid if the system later moves (§3.4).
- `level` (integer, required): every migration up to and including `level`
  is in the repository, deferred, or declined. `0` means none has been
  reviewed. It is called a level, not a version, to keep it apart from the
  system's release versions (§2).
- `deferred` (array of integers, optional, default empty): migrations at or
  below `level` that the owner chose to be asked about again.
  Applying skills offer them on every run until they are applied or
  declined.
- `[declined]` (table, optional): declined migrations, keyed by number (a
  bare TOML key such as `3`), each with the owner's reason, or `""`. They
  are not offered again unless the owner names one. TOML reads every key as
  text, so a key is the migration number written in plain decimal (`3`,
  never `03` or `+3`), and readers MUST convert keys to integers before
  comparing them with `level`, `deferred`, or a migration's number.

The stamp SHOULD open with a comment naming the system and saying that
`deferred` and `declined` may be edited by hand.

### 3.3 The system's own keys

A system keeps anything else it records in a table named after the system:
`[repo-setup]` above, with sub-tables as it needs (`[repo-setup.declined]`
for things the owner turned down that are not migrations, such as an
optional piece). This spec never adds keys inside that table, and a system
never adds keys outside it, so neither can collide with the other as both
change. Readers MUST ignore keys and tables they don't know.

### 3.4 Names and sources

Systems are named by bare names, so stamps stay short and readable;
publishers SHOULD choose distinctive ones (the plugin's name, for a plugin).
The `source` detects the rare clash rather than preventing it. A stamp
**belongs to** a system of its name when the stamp's `source` is the system's
`source` or one of its `former_sources`, the addresses it was published from
before (§4.2):

- An applying skill that finds an existing stamp of its name that does not
  belong to its system MUST stop and tell the owner, rather than read or
  rewrite another system's stamp. A stamp with a former source is its own,
  and it carries on as usual.
- An applying skill MUST NOT change an existing stamp's `source` except by a
  migration, which the owner can defer or decline like any other: copies of
  the system from before the move stop on the rewritten stamp. A stamp that
  keeps a former source keeps working.
- A reader that finds several installed systems with one name matches each
  stamp to the one it belongs to, and reports a clash when it belongs to
  none.

### 3.5 A repository with no stamp

A repository without a stamp for a system it plainly uses (its files are
there) is treated as level `0`: every migration is a candidate, and its
**Detect** line (§4.3) decides whether the repository already has it. The
applying skill writes the stamp at the end of that run.

## 4. The migrations file

### 4.1 Location

A system's migrations live in `MIGRATIONS.md`, in the directory of its
applying skill (beside its `SKILL.md`). It is a separate file from any
release changelog: release notes are for users of the system, migrations are
for repositories it set up.

### 4.2 Header

The file starts with YAML front matter giving the spec version, the system's
name, its source, and any former sources, then prose for human readers:

```markdown
---
stamp: 1
system: repo-setup
source: https://github.com/chocs-cat/repo-setup
former_sources: [https://github.com/johnfoland/repo-setup]
---

# repo-setup migrations

Each entry is a change existing repositories may want. …
```

`system` MUST match the stamp's file name, and the stamp MUST belong to the
system (§3.4). The stamp in §3.2 does: it was written before this system moved.

`former_sources` (optional) lists the addresses the system was published from
before, as a YAML flow list on one line, so that simple line-based parsers can
read it. A system MUST list only addresses it was itself published from.
Readers MUST ignore front matter keys they don't know.

The current level is the highest entry number in the file; it is not stored
separately, so it cannot drift.

### 4.3 Entries

Each migration is a level-2 heading `## <N>: <title>`, newest first,
followed by a list of fields:

```markdown
## 3: CI's skip filter lists every path the checks don't read

- **Area:** ci
- **Requires:** 2
- **Detect:** the `changes` job matches files against a `SKIP` pattern that
  lists the repo's unread paths, not a hard-coded `^docs/`.
- **Apply:** move the pattern into a `SKIP` env on the `filter` step, …
```

- **Detect** (required, except in a baseline): how an agent tells whether the
  repository already has this change, in prose precise enough to check. It is
  what keeps a migration safe to offer to a repository that got there another
  way. It is prose only: readers decide whether a repository is behind from
  levels (§6), and an agent is present whenever **Detect** is read.
- **Apply** (required, except in a baseline): how to bring a repository that
  lacks it up to it, written for an agent: what to change, what to keep, what
  to check first, and when to ask the owner instead.
- **Area** (optional): the part of the system's output the change belongs
  to. A repository without that area skips the migration. The system defines
  its areas; an entry without one applies to every repository.
- **Requires** (optional): migrations that **Apply** assumes are already in
  place: `<N>` for this system's, `<system> <N>` for another system's
  (`relay 2`).
- **Supersedes** (optional): earlier migrations of this system that this one
  replaces outright. A repository that lacks them takes only this one, so its
  **Apply** covers repositories with and without them.
- **Scope** (optional): `tracked` (the default) or `local`. A `local`
  migration changes files git does not track (a git-ignored working
  directory). The stamp cannot vouch for those, since it travels with the
  repository and they don't, so applying skills check every `local`
  migration's **Detect** on every run, whatever the stamp's level.
- **Since** (optional): the system release that introduced it, for humans.

A system that predates this spec MAY make migration 1 a baseline: "everything the
skill set up before migrations existed; nothing to apply." Unstamped
repositories then start their review at the migrations that follow. A baseline
has no fields, **Detect** and **Apply** included, only prose saying what it
covers.

## 5. Updating a repository

An applying skill updates its own system only, in this order.

1. **Collect candidates:** every migration above `level`, plus those in
   `deferred`, plus every `local` migration. Drop those in `[declined]`,
   those whose **Area** the repository lacks, those whose **Detect** says the
   repository already has them, and those a remaining candidate
   **Supersedes**.
2. **Ask the owner** which to apply, describing each by what it changes for
   them, not by its number alone. For the rest, ask whether to defer them
   (ask again next time) or decline them (with a reason).
3. **Check requirements.** A requirement of this system is met when the
   repository has it (by **Detect**), it was picked, or a picked or present
   migration supersedes it; if one is unmet, name it and ask whether to add
   it or drop the migration that needs it. A requirement of another system
   is met when that system's stamp has a `level` at or above it and doesn't
   list it in `deferred` or `[declined]`; if one is unmet, hold that
   migration back and tell the owner which system to update first.
4. **Apply** the picked migrations oldest first, so each finds what the
   earlier ones put in place.
5. **Write the stamp:** `level` becomes the current level, whatever was
   picked, since every migration up to it has now been reviewed. `deferred`
   and `[declined]` take this run's answers; a migration that was applied,
   or found already present, leaves both, and one held back for another
   system goes in `deferred`. A new stamp takes the system's current
   `source`; an existing one keeps its own unless a picked migration changes
   it (§3.4).
6. **Land it as one change** (one commit or pull request), the stamp
   included, so the repository's history shows the move from one level to
   the next. One change updates one system: a tool that offers to update
   every system in a repository runs their applying skills one after
   another, each landing its own change.

**One named migration.** When the owner asks for a single migration ("apply
migration 3"), apply just that one, remove it from `deferred` and `[declined]`, and
leave `level` where it is: the migrations between have not been reviewed.

## 6. Reading stamps

A reader reports, for each repository and each stamp in it:

- the system and the repository's `level`;
- the system's current level, from its installed `MIGRATIONS.md`, when the
  reader can find it;
- **pending:** migrations above `level` that are not declined, plus
  `deferred` ones. A repository is **behind** when pending is not empty.

Pending is counted from levels alone, without **Detect**, so it can include
changes a repository already has by other means; the next update finds those
and drops them.

Finding a system's installed `MIGRATIONS.md` depends on where the reader's
agents keep skills (for example `~/.claude/skills/<name>/`,
`~/.agents/skills/<name>/`, or a plugin's installed copy); this spec only
fixes the file's name, its place beside the applying skill, and its header.
Installed copies that one stamp belongs to (§3.4) are copies of one system,
even when an older copy gives a former `source`. When they disagree, the
reader SHOULD report the highest level and say that copies differ.

A reader MUST NOT apply migrations itself or edit a stamp. It MAY offer to
start an agent session that runs the applying skill.

## 7. Versioning this spec

The stamp's `stamp` key and the migrations file's `stamp` front matter give
the format version. A reader that meets a higher version than it knows
SHOULD show the stamp's `level` and say it cannot interpret the rest.

## Appendix A. Prior art

- **Copier** records a template's source, version, and the answers given in
  `.copier-answers.yml`, and `copier update` replays the template's diff onto
  the project. **Cruft** does the same for Cookiecutter templates
  (`.cruft.json`). Both apply changes as template diffs: deterministic, and
  needing no agent, but limited to what a text diff can express and to
  projects that still resemble the template. Stamp describes changes in
  prose for an agent, which covers changes a diff cannot express (fold these
  paragraphs into that entry; widen this pattern to match the repository's
  own paths; turn on a repository setting), and **Detect** makes them safe
  for repositories that drifted or got there by hand. A system can use both:
  Copier for boilerplate files, Stamp for the rest.
- **Database migration tools** (Rails, Alembic, Flyway) number changes and
  record the applied level in the target. Stamp borrows that, adding the
  owner's choice: a migration can be deferred or declined, and the reason is
  kept.
- **Yeoman** stores generator settings in `.yo-rc.json`, without a record of
  what has been applied since.

## Appendix B. Settled questions, and why

- **`level`, not `version`, and bare migration numbers:** so neither is
  mistaken for a release version.
- **A system's own keys in a table of its name:** the spec owns the top
  level, so neither side can collide with the other as both change.
- **Bare names, with `source` to detect clashes:** short, readable file
  names; the rare clash is caught rather than designed away. A system that
  moves lists its `former_sources`, so its own move is not taken for a clash.
- **One system per change:** each update stays reviewable, one system's bad
  migration can't block another's, and cross-system needs are stated as
  **Requires** and checked against the other system's stamp.
- **Prose-only Detect:** readers need only levels; detection happens during
  an update, where an agent is present, so no reader runs a system's code in
  your repositories.
- **A baseline has no fields:** there is nothing to detect or apply, so
  required fields would hold filler.
