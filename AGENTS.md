# stamp-spec

Instructions for coding agents. Codex reads this file; Claude Code reads it
through `CLAUDE.md`'s `@AGENTS.md` import.

The Stamp specification: a convention for agent skills that write files into
repositories, so a repository records which of a skill's changes it has
reviewed (a stamp at `.agents/<system>.toml`) and the skill describes each
change for an agent to apply (`MIGRATIONS.md`). The product is `SPEC.md`;
README.md introduces it for readers and adopters. `src/stamp_check.py` is
`stamp-check`, the validator adopters run on their repositories.

## Before you start

- Read `docs/decisions.md`. Those questions are settled: don't reopen one
  unless the user asks. When the user settles a new one, add an entry, and
  keep SPEC.md's *Settled questions, and why* appendix in step.

## Commands

- `npm ci`: set up a fresh checkout (Node from `.node-version`; uv must be
  installed too).
- `make check`: everything CI checks. Run it before every push.
- `make lint` (markdownlint), `make links`, `make python` (ruff), `make test`
  or `make self` (`stamp-check` on this repository): one part, for the loop
  while working.

## Workflow

- One branch and pull request per change. Don't commit to `master` directly.
- Conventional Commits for pull request titles, as *Releases* describes.
- CI must pass before a merge; don't bypass a failing required check (no
  `gh pr merge --admin`).
- Keep README.md in step with SPEC.md, in the same pull request. To write,
  check or update README.md, use repokit's readme skill (`repokit:readme`).
- CI runs `make check` on one Linux job (Node from `.node-version`); change
  the matrix in `[repokit.ci]` in `.agents/repokit.toml`, and keep it small:
  a job needs a reason there.

## Conventions

- **The spec stays generic.** repo-setup and relay appear only as examples;
  no rule may depend on one system's conventions, paths, or tools, since
  other people's skills adopt it.
- **Examples obey the rules.** Every TOML and Markdown example in SPEC.md
  must be valid under the spec as written; when a rule changes, update the
  examples in the same pull request.
- **The validator follows the spec.** A change to a rule changes
  `src/stamp_check.py` and its tests in the same pull request. A broken MUST
  or a missing required part is an error; a SHOULD, or a likely mistake the
  spec allows, is a warning. It stays standard library only. relay and repokit
  are tested at the commits `tests/plugins.toml` pins.
- **Two version numbers.** The document's version (release-please's, in the
  *Version* line) changes with every release. The format version (`stamp = 1`
  in stamps, `stamp: 1` in migrations files) changes only when an existing
  stamp or migrations file would no longer read correctly; such a change is a
  breaking change (`feat!`).
- **Nothing private.** The repository will be public: no personal paths,
  hostnames, or private repositories in files, examples, or issues.

## Roadmap: GitHub Issues

The roadmap is the issue list on `chocs-cat/stamp-spec`. Keep it current:

- **File ideas as issues, don't just mention them.** When you or the user
  come up with a feature, a follow-up, a bug, or a loose end you won't handle
  now, create an issue without asking first. Unplanned thoughts get the
  `idea` label; add an area label (`spec`, `docs`, `tooling`) and a type label
  (`bug`, `enhancement`, `question`) where one fits.
- **The repo is public, and so are its issues.** Write them for any reader:
  no private paths, hostnames, or personal details.
- Before starting work, look for an existing issue and reference it. Close
  issues from the pull request that resolves them (`Fixes #12` in its body).
- Comment on an issue when you learn something that matters to whoever picks
  it up next.

## Releases

Releases are automated with release-please, from Conventional Commits. To
cut one, use repokit's release skill (`repokit:release`): it reviews the
release pull request against its commits, merges it on the maintainer's
go-ahead, and verifies what that publishes.

- **Conventional Commits** for commit messages and pull request titles (CI
  checks titles): `feat:`, `fix:`, `docs:`, `ci:`, `build:`, `chore:`, with a
  scope where useful. The type decides the version bump and the changelog
  entry, so choose it for the effect on the spec's readers: a new or changed
  rule is `feat`, a correction of a rule's wording or an example is `fix`,
  `feat!` or a `BREAKING CHANGE:` footer marks a change existing stamps or
  migrations files would break under (minor while below 1.0). Other types
  release nothing on their own. Pull requests are squash-merged, so the title
  is the commit release-please reads.
- Don't edit versions or `CHANGELOG.md`; release-please owns them, including
  SPEC.md's *Version* line and `stamp-check`'s `__version__`. It keeps
  a release pull request open, and merging it tags `vX.Y.Z` and creates the
  GitHub release. That merge is the maintainer's call.
- To force a version, add a `Release-As: X.Y.Z` footer to a commit. To fix the
  type or wording of an already-merged pull request, add a
  `BEGIN_COMMIT_OVERRIDE` … `END_COMMIT_OVERRIDE` block with the corrected
  message to its body before the release pull request merges.
- Never move or delete a pushed release tag. A bad release is fixed forward.
