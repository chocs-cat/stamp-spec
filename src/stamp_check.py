"""Check a repository against the Stamp specification (SPEC.md).

It reads the migrations files a repository ships (`MIGRATIONS.md` beside a
`SKILL.md`) and the stamps it holds (`.agents/*.toml`), and compares the two
where the repository holds a stamp of a system it ships. It reads files only:
no network, no agent, and the same output for the same files.

A broken rule is an error. Advice the spec gives, and text that is allowed but
is probably a mistake, is a warning. It does not judge whether **Detect** and
**Apply** are well written.
"""

import argparse
import itertools
import os
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.2.0"  # x-release-please-version

# The format version this checker knows, in stamps and migrations files alike.
FORMAT = 1
SKIPPED_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__"}
STAMP_KEYS = {"stamp", "source", "level", "deferred", "declined"}
FIELDS = {"Area", "Requires", "Supersedes", "Detect", "Apply", "Scope", "Since"}

NUMBER = re.compile(r"[1-9][0-9]*")
NAME = re.compile(r"[A-Za-z0-9][\w.-]*")
URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s,\[\]'\"]+")
HEADING = re.compile(r"## ([1-9][0-9]*): \S")
FIELD = re.compile(r"[-*+] +\*\*([^*:]+):\*\*(.*)")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
FRONT_MATTER_KEY = re.compile(r"([^\s:#][^:]*):(?:\s+(.*))?")
STAMP_LINE = re.compile(r"\s*stamp\s*=", re.MULTILINE)


@dataclass(frozen=True, order=True)
class Problem:
    path: str
    line: int
    section: str
    message: str
    severity: str = "error"

    def __str__(self):
        return f"{self.path}:{self.line}: {self.severity}: {self.message} (§{self.section})"


@dataclass
class Migration:
    number: int
    line: int
    fields: dict = field(default_factory=dict)  # name -> (line, value)


@dataclass
class Migrations:
    """What a stamp is compared with. `level` is None when it can't be known."""

    system: str
    addresses: set
    level: int | None


class Report:
    """Collects the problems of one file."""

    def __init__(self, path, problems):
        self.path, self.problems = path, problems

    def error(self, line, section, message):
        self.problems.append(Problem(self.path, line, section, message))

    def warn(self, line, section, message):
        self.problems.append(Problem(self.path, line, section, message, "warning"))


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def read(path, report, section):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        report.error(1, section, f"can't read the file: {e}")
        return None


# Migrations files


def scalar(value):
    """A one-line YAML scalar without its trailing comment and quotes."""
    if value[:1] in ("'", '"'):
        end = value.find(value[0], 1)
        if end > 0 and re.fullmatch(r"\s*(#.*)?", value[end + 1 :]):
            return value[1:end]
        return value
    return re.split(r"(?:^|\s+)#", value, maxsplit=1)[0].strip()


def front_matter(lines, report):
    """Return ({key: (line, raw value)}, index of the first line after it), or None."""
    if not lines or lines[0].rstrip() != "---":
        report.error(1, "4.2", "no front matter: the file must start with a `---` line")
        return None
    end = next((i for i, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), None)
    if end is None:
        report.error(1, "4.2", "the front matter has no closing `---` line")
        return None
    fields = {}
    for number, line in enumerate(lines[1:end], 2):
        match = FRONT_MATTER_KEY.fullmatch(line.rstrip())
        if not match:
            continue  # a comment, a blank line, or part of a key we don't know
        key = match[1].strip()
        if key in fields:
            report.error(number, "4.2", f"`{key}` is given twice")
        fields[key] = (number, (match[2] or "").strip())
    return fields, end + 1


def check_source(fields, report):
    if "source" not in fields:
        report.error(1, "4.2", "the front matter has no `source`")
        return None
    line, raw = fields["source"]
    source = scalar(raw)
    if not URL.fullmatch(source):
        report.error(line, "4.2", f"`source` {source!r} isn't a URL")
    return source


def check_former_sources(fields, source, report):
    if "former_sources" not in fields:
        return []
    line, raw = fields["former_sources"]
    match = re.fullmatch(r"\[(.*)\]\s*(?:#.*)?", raw)
    if not match:
        report.error(line, "4.2", "`former_sources` isn't a list on one line, `[<url>, <url>]`")
        return []
    items = [item.strip() for item in match[1].split(",")]
    if items[-1] == "":
        items.pop()  # an empty list, or a trailing comma, which YAML allows
    former = []
    for address in map(scalar, items):
        if not URL.fullmatch(address):
            report.error(line, "4.2", f"`former_sources` holds {address!r}, which isn't a URL")
        elif address == source:
            report.warn(line, "4.2", "`former_sources` lists the current `source`")
        elif address in former:
            report.warn(line, "4.2", f"`former_sources` lists {address} twice")
        else:
            former.append(address)
    return former


def parse_entries(lines, start, report):
    """Return the migrations, and whether every level-2 heading was one."""
    entries, current, value, fence, clean = [], None, None, None, True
    for number, line in enumerate(lines[start:], start + 1):
        match = FENCE.fullmatch(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = None
        elif match:
            fence = match[1]
        elif re.match(r"##(\s|$)", line):
            value = None
            heading = HEADING.match(line)
            if heading:
                current = Migration(int(heading[1]), number)
                entries.append(current)
            else:
                report.error(number, "4.3", f"{line.strip()!r} isn't a `## <N>: <title>` heading")
                current, clean = None, False
            continue
        elif current and (found := FIELD.match(line)):
            name = found[1].strip()
            if name in current.fields:
                report.error(number, "4.3", f"migration {current.number} gives **{name}** twice")
            elif name not in FIELDS:
                report.warn(number, "4.3", f"**{name}** isn't a field the spec defines")
            value = [found[2]]
            current.fields[name] = (number, value)
            continue
        elif line.strip() and not line[0].isspace():
            value = None  # prose after the list, not part of a field
        if value is not None:
            value.append(line)
    for entry in entries:
        entry.fields = {name: (at, " ".join(" ".join(v).split())) for name, (at, v) in entry.fields.items()}
    return entries, clean


def check_order(entries, report):
    for newer, older in itertools.pairwise(entries):
        if older.number != newer.number - 1:
            report.error(
                older.line,
                "4.3",
                f"migration {older.number} follows {newer.number}: entries go newest first, without gaps or repeats",
            )
    if entries and entries[-1].number != 1:
        report.error(entries[-1].line, "2", f"the oldest migration is {entries[-1].number}: numbering starts at 1")


def check_numbers(entry, name, system, report):
    """Check a Requires or Supersedes list."""
    line, value = entry.fields[name]
    form = "`<N>` or `<system> <N>`" if name == "Requires" else "`<N>`"
    for item in (part.strip().strip("`") for part in value.split(",")):
        *other, number = item.split(" ")
        valid = NUMBER.fullmatch(number) and len(other) <= 1 and all(map(NAME.fullmatch, other))
        if not valid or (other and name == "Supersedes"):
            report.error(line, "4.3", f"**{name}** holds {item!r}, not {form} (separate several with commas)")
        elif other and other[0] != system:
            continue  # another system's migration, which this repository can't show
        elif int(number) >= entry.number:
            report.error(line, "4.3", f"migration {entry.number}'s **{name}** names {number}, not an earlier migration")


def check_entry(entry, system, report):
    # A migration 1 with no fields is a baseline: there is nothing to apply.
    if entry.number == 1 and not entry.fields:
        return
    for name in ("Detect", "Apply"):
        if name not in entry.fields:
            report.error(entry.line, "4.3", f"migration {entry.number} has no **{name}**")
    for name, (line, value) in entry.fields.items():
        if name not in FIELDS:
            continue
        if not value:
            report.error(line, "4.3", f"migration {entry.number}'s **{name}** is empty")
        elif name in ("Requires", "Supersedes"):
            check_numbers(entry, name, system, report)
        elif name == "Scope" and value.strip("`") not in ("tracked", "local"):
            report.error(line, "4.3", f"**Scope** is {value!r}, not `tracked` or `local`")


def check_migrations(path, report):
    """Check one migrations file; return its Migrations, or None if its header can't say."""
    text = read(path, report, "4.1")
    if text is None:
        return None
    if not (path.parent / "SKILL.md").is_file():
        report.error(1, "4.1", "there is no SKILL.md beside it: it belongs in its applying skill's directory")
    lines = text.splitlines()
    parsed = front_matter(lines, report)
    if parsed is None:
        return None
    fields, body = parsed
    line, raw = fields.get("stamp", (1, None))
    version = raw and re.split(r"\s+#", raw, maxsplit=1)[0]
    if not version or not NUMBER.fullmatch(version):
        report.error(line, "4.2", f"the front matter needs `stamp: {FORMAT}`")
    elif int(version) != FORMAT:
        report.error(line, "7", f"format version {version} is newer than this checker knows; the rest is unchecked")
        return None
    line, raw = fields.get("system", (1, ""))
    system = scalar(raw)
    if not system:
        report.error(line, "4.2", "the front matter has no `system`")
    elif not NAME.fullmatch(system):
        report.error(line, "4.2", f"`system` {system!r} can't name a stamp file")
    source = check_source(fields, report)
    former = check_former_sources(fields, source, report)
    entries, clean = parse_entries(lines, body, report)
    check_order(entries, report)
    for entry in entries:
        check_entry(entry, system, report)
    if not entries and clean:
        report.warn(1, "4.3", "the file has no migrations")
    if not system or not source:
        return None
    level = max((entry.number for entry in entries), default=0) if clean else None
    return Migrations(system, {source, *former}, level)


# Stamps


def line_of(text, pattern):
    match = re.search(pattern, text, re.MULTILINE)
    return text.count("\n", 0, match.start()) + 1 if match else 1


def key_line(text, key):
    name = rf"[\"']?{re.escape(key)}[\"']?"
    return line_of(text, rf"^[ \t]*(?:{name}[ \t]*[.=]|\[+[ \t]*{name}[ \t]*[\].])")


def check_stamp_comment(text, system, report):
    comment = []
    for line in text.splitlines():
        if not line.startswith("#"):
            break
        comment.append(line)
    comment = " ".join(comment)
    if not all(word in comment for word in (system, "deferred", "declined")):
        message = f"the stamp should open with a comment naming {system} and saying `deferred` and `declined`"
        report.warn(1, "3.2", f"{message} may be edited by hand")


def check_deferred(data, text, report):
    """Check `deferred` and return its migration numbers."""
    value, line = data.get("deferred", []), key_line(text, "deferred")
    if not isinstance(value, list) or not all(is_int(n) and n > 0 for n in value):
        report.error(line, "3.2", "`deferred` isn't an array of migration numbers")
        return []
    if len(set(value)) != len(value):
        report.warn(line, "3.2", "`deferred` lists a migration twice")
    level = data.get("level")
    for number in sorted(set(value)):
        if is_int(level) and 0 <= level < number:
            report.error(line, "3.2", f"`deferred` lists {number}, above `level` {level}")
    return value


def check_declined(data, text, report):
    """Check `[declined]` and return its migration numbers with their lines."""
    table = data.get("declined", {})
    if not isinstance(table, dict):
        report.error(key_line(text, "declined"), "3.2", "`declined` isn't a table")
        return {}
    numbers = {}
    for key, reason in table.items():
        line = key_line(text, key)
        if not NUMBER.fullmatch(key):
            report.error(line, "3.2", f"`[declined]` key {key!r} isn't a migration number in plain decimal")
            continue
        numbers[int(key)] = line
        if not isinstance(reason, str):
            report.error(line, "3.2", f'`[declined]` gives {key} no reason as text (`""` for none)')
    return numbers


def check_against(migrations, data, declined, text, report):
    """Compare a stamp with the migrations files of its system in the same repository."""
    addresses = set().union(*(m.addresses for m in migrations))
    source = data.get("source")
    if isinstance(source, str) and source not in addresses:
        message = f"`source` {source} is neither the `source` nor a former source of the system shipped here"
        report.error(key_line(text, "source"), "3.4", message)
        return
    if any(m.level is None for m in migrations):
        return
    current, level = max(m.level for m in migrations), data.get("level")
    if is_int(level) and level > current:
        report.error(key_line(text, "level"), "2", f"`level` is {level}, but the newest migration is {current}")
    for number, line in declined.items():
        if number > current:
            report.error(line, "3.2", f"`[declined]` names {number}, but the newest migration is {current}")


def check_stamp(path, shipped, report):
    """Check one file in .agents/. Return whether it is meant as a stamp."""
    system = path.stem
    migrations = [m for m in shipped if m.system == system]
    text = read(path, report, "3.1")
    if text is None:
        return True
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        if not migrations and not STAMP_LINE.search(text):
            return False
        report.error(1, "3.1", f"the file isn't valid TOML: {e}")
        return True
    if "stamp" not in data and not migrations:
        return False
    version = data.get("stamp")
    if not is_int(version) or version < 1:
        report.error(key_line(text, "stamp"), "3.2", f"the stamp needs an integer `stamp = {FORMAT}`")
    elif version != FORMAT:
        message = f"format version {version} is newer than this checker knows; the rest is unchecked"
        report.error(key_line(text, "stamp"), "7", message)
        return True
    source = data.get("source")
    if not isinstance(source, str):
        report.error(key_line(text, "source"), "3.2", "the stamp needs a `source`, as text")
    elif not URL.fullmatch(source):
        report.error(key_line(text, "source"), "3.2", f"`source` {source!r} isn't a URL")
    level = data.get("level")
    if not is_int(level) or level < 0:
        report.error(key_line(text, "level"), "3.2", "the stamp needs a `level`: an integer, 0 or more")
    deferred = check_deferred(data, text, report)
    declined = check_declined(data, text, report)
    for number in sorted(set(deferred) & set(declined)):
        report.warn(declined[number], "3.2", f"migration {number} is both deferred and declined")
    for key, value in data.items():
        if key in STAMP_KEYS:
            continue
        if key != system:
            report.error(key_line(text, key), "3.3", f"`{key}` is outside the system's own table, `[{system}]`")
        elif not isinstance(value, dict):
            report.error(key_line(text, key), "3.3", f"`{key}` isn't a table")
    check_stamp_comment(text, system, report)
    if migrations:
        check_against(migrations, data, declined, text, report)
    return True


# The repository


def is_migrations_file(path):
    """Whether a MIGRATIONS.md is Stamp's: beside a SKILL.md, or with `stamp` front matter."""
    if (path.parent / "SKILL.md").is_file():
        return True
    text = path.read_text(encoding="utf-8", errors="replace")
    return re.match(r"---[ \t]*\n(?:(?!---).*\n)*?stamp:", text) is not None


def find_migrations(root):
    """Every migrations file under root, leaving out dependencies and nested checkouts."""
    found = []
    for directory, subdirs, files in os.walk(root):
        here = Path(directory)
        subdirs[:] = [d for d in subdirs if d not in SKIPPED_DIRS and not (here / d / ".git").exists()]
        if "MIGRATIONS.md" in files and is_migrations_file(here / "MIGRATIONS.md"):
            found.append(here / "MIGRATIONS.md")
    return sorted(found)


def check(root):
    """Return the problems found under root, sorted, and how many files of each kind were checked."""
    root, problems, shipped = Path(root), [], []
    migrations = find_migrations(root)
    for path in migrations:
        result = check_migrations(path, Report(path.relative_to(root).as_posix(), problems))
        if result:
            shipped.append(result)
    stamps = 0
    for path in sorted((root / ".agents").glob("*.toml")):
        if path.is_file():
            stamps += check_stamp(path, shipped, Report(path.relative_to(root).as_posix(), problems))
    return sorted(problems), len(migrations), stamps


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="stamp-check",
        description="Check a repository's MIGRATIONS.md files and .agents/*.toml stamps against the Stamp spec.",
        epilog="Exits 0 when there are no errors (warnings are allowed), 1 when there are, "
        "and 2 when there is nothing to check.",
    )
    parser.add_argument("path", nargs="?", default=".", help="the repository's root (default: the current directory)")
    parser.add_argument("--version", action="version", version=f"stamp-check {__version__}")
    root = Path(parser.parse_args(argv).path)
    if not root.is_dir():
        print(f"stamp-check: {root} isn't a directory", file=sys.stderr)
        return 2
    problems, migrations, stamps = check(root)
    if not migrations and not stamps:
        print(f"stamp-check: no migrations file or stamp in {root}", file=sys.stderr)
        return 2
    for problem in problems:
        print(problem)
    errors = sum(problem.severity == "error" for problem in problems)
    warnings = len(problems) - errors
    print(f"checked {migrations} migrations file(s), {stamps} stamp(s): {errors} error(s), {warnings} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
