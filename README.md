<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
  <img alt="stamp-spec" src="docs/logo-light.svg" height="64">
</picture>

Stamp is a convention for agent skills that write files into repositories and
change what they write over time. The repository keeps a small **stamp**
recording which of a skill's changes it has reviewed, applied, put off, or
turned down; the skill keeps a **migrations file** describing each change, how
to tell whether a repository already has it, and how an agent applies it. An
update offers the owner only what is new, and a project dashboard can show
which repositories are behind.

The specification is [SPEC.md](SPEC.md). It is a draft: expect changes
before 1.0.

## Using it

**In a skill:** put a `MIGRATIONS.md` beside the skill's `SKILL.md`, with the
front matter and entries SPEC.md §4 describes, and have the skill update
repositories as §5 describes. If the skill's repository moves, list its old
address in `former_sources` (§4.2), so the stamps already written keep working.

**In a tool that lists projects:** read each repository's `.agents/*.toml`
stamps and compare their `level` with the installed skill's migrations, as
§6 describes.

### Checking a repository

`stamp-check` checks the migrations files a repository ships and the stamps it
holds against the spec, and that the two agree when it has both for one
system. It needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or later,
which uv downloads if it is missing. Run it at the repository's root, or in its
CI:

```sh
uvx --from git+https://github.com/chocs-cat/stamp-spec@<tag> stamp-check
```

`<tag>` is one of this repository's
[releases](https://github.com/chocs-cat/stamp-spec/releases), v0.3.0 or later.
In GitHub Actions, add the `astral-sh/setup-uv` step before it; nothing else
needs installing. Each problem is printed with its file, line and the section
of SPEC.md behind it. Errors make it exit 1; warnings don't. It exits 2 when
it finds neither a migrations file nor a stamp. It can't tell whether a
migration's **Detect** and **Apply** are well written.

## Development

`make check` runs everything CI runs: markdownlint and a link check over the
Markdown, and the validator's lint and tests, which include a run on two real
plugins. It needs Node and uv; run `npm ci` first.

## License

MIT; see [LICENSE](LICENSE).
