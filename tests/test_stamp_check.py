import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path

import stamp_check

SPEC = Path(__file__).parent.parent / "SPEC.md"

MIGRATIONS = """\
---
stamp: 1
system: demo
source: https://example.com/new/demo
former_sources: [https://example.com/old/demo]
---

# demo migrations

- **Area:** prose before the first entry is not an entry.

## 3: Third

- **Area:** `ci`
- **Requires:** 2, other 7
- **Detect:** the file
  has a line.
- **Apply:** add it:

  ```markdown
  ## not a heading
  - **Detect:** not a field
  ```

## 2: Second

- **Scope:** local
- **Supersedes:** 1
- **Since:** demo 0.2.0
- **Detect:** it is there.
- **Apply:** put it there.

## 1: Baseline

Everything before migrations existed. Nothing to apply.
"""

STAMP = """\
# Written by demo. Edit `deferred` or `declined` by hand.
stamp = 1
source = "https://example.com/new/demo"
level = 3
deferred = [2]

[declined]
1 = "not wanted"

[demo]
pieces = ["ci"]

[demo.declined]
logo = ""
"""


class Case(unittest.TestCase):
    def run_check(self, migrations=MIGRATIONS, stamp=STAMP, name="demo", skill=True):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            if migrations is not None:
                update = root / "skills" / "update"
                update.mkdir(parents=True)
                (update / "MIGRATIONS.md").write_text(migrations, encoding="utf-8")
                if skill:
                    (update / "SKILL.md").write_text("---\nname: update\n---\n", encoding="utf-8")
            if stamp is not None:
                (root / ".agents").mkdir()
                (root / ".agents" / f"{name}.toml").write_text(stamp, encoding="utf-8")
            return stamp_check.check(root)

    def assert_clean(self, **files):
        self.assertEqual([str(p) for p in self.run_check(**files)[0]], [])

    def assert_problem(self, message, severity="error", line=None, **files):
        """Exactly one problem, so that a rule is not reported twice."""
        problems = self.run_check(**files)[0]
        self.assertEqual(len(problems), 1, [str(p) for p in problems])
        self.assertIn(message, problems[0].message)
        self.assertEqual(problems[0].severity, severity)
        if line is not None:
            self.assertEqual(problems[0].line, line)


class MigrationsFile(Case):
    def edit(self, old, new):
        self.assertIn(old, MIGRATIONS)
        return MIGRATIONS.replace(old, new, 1)

    def test_valid(self):
        self.assert_clean()
        self.assertEqual(self.run_check()[1:], (1, 1))

    def test_valid_variants(self):
        for old, new in [
            ("system: demo", 'system: "demo" # the plugin'),
            ("system: demo", "system: demo\nowner:\n  - someone"),
            ("former_sources: [https://example.com/old/demo]", "former_sources: []"),
            ("former_sources: [https://example.com/old/demo]\n", ""),
            ("**Requires:** 2, other 7", "**Requires:** demo 2"),
            ("Everything before", "- **Detect:** always.\n- **Apply:** nothing.\n\nEverything before"),
        ]:
            with self.subTest(new):
                self.assert_clean(migrations=self.edit(old, new))

    def test_header(self):
        for old, new, message in [
            ("stamp: 1\n", "", "needs `stamp: 1`"),
            ("stamp: 1\n", 'stamp: "1"\n', "needs `stamp: 1`"),
            ("stamp: 1\n", "stamp: 1\nstamp: 1\n", "`stamp` is given twice"),
            ("source: https://example.com/new/demo\n", "", "no `source`"),
            ("https://example.com/old/demo]", "https://example.com/old/demo, nope]", "'nope', which isn't a URL"),
            ("[https://example.com/old/demo]", "https://example.com/old/demo", "isn't a list on one line"),
            ("[https://example.com/old/demo]", "\n  - https://example.com/old/demo", "isn't a list on one line"),
        ]:
            with self.subTest(new or f"no {old}"):
                self.assert_problem(message, migrations=self.edit(old, new), stamp=None)

    def test_no_system(self):
        self.assert_problem("no `system`", migrations=self.edit("system: demo\n", ""), stamp=None)
        self.assert_problem("can't name a stamp", migrations=self.edit("system: demo", "system: a/b"), stamp=None)

    def test_no_front_matter(self):
        self.assert_problem("no front matter", migrations="# demo\n", stamp=None)
        self.assert_problem("no closing", migrations="---\nstamp: 1\n", stamp=None)

    def test_newer_format_stops(self):
        migrations = self.edit("stamp: 1", "stamp: 2").replace("## 3:", "## v3:")
        self.assert_problem("newer than this checker knows", migrations=migrations, stamp=None)

    def test_redundant_former_source_warns(self):
        migrations = self.edit("old/demo]", "old/demo, https://example.com/new/demo]")
        self.assert_problem("lists the current", "warning", migrations=migrations)

    def test_headings(self):
        for new in ("## v3: Third", "## 03: Third", "## 3 Third", "## 3:", "## Notes"):
            with self.subTest(new):
                self.assert_problem(
                    "isn't a `## <N>: <title>` heading", line=12, migrations=self.edit("## 3: Third", new)
                )

    def test_order(self):
        self.assert_problem("migration 2 follows 4", migrations=self.edit("## 3:", "## 4:"))
        self.assert_problem(
            "migration 2 follows 2", migrations=self.edit("## 3:", "## 2:").replace("2, other", "1, other"), stamp=None
        )
        migrations = MIGRATIONS[: MIGRATIONS.index("## 1:")].replace("- **Supersedes:** 1\n", "")
        self.assert_problem("numbering starts at 1", migrations=migrations)

    def test_required_fields(self):
        migrations = self.edit("- **Detect:** it is there.\n", "")
        self.assert_problem("migration 2 has no **Detect**", line=25, migrations=migrations)
        self.assert_problem("**Apply** is empty", migrations=self.edit("**Apply:** put it there.", "**Apply:**"))
        partial = self.edit("Everything before", "- **Detect:** always.\n\nEverything before")
        self.assert_problem("migration 1 has no **Apply**", migrations=partial)

    def test_field_values(self):
        for old, new, message in [
            ("**Requires:** 2,", "**Requires:** 3,", "names 3, not an earlier migration"),
            ("**Requires:** 2,", "**Requires:** v2,", "holds 'v2'"),
            ("**Requires:** 2,", "**Requires:** 2 and", "holds '2 and other 7'"),
            ("**Supersedes:** 1", "**Supersedes:** other 1", "**Supersedes** holds 'other 1'"),
            ("**Scope:** local", "**Scope:** global", "not `tracked` or `local`"),
            ("- **Scope:** local", "- **Scope:** local\n- **Scope:** local", "gives **Scope** twice"),
        ]:
            with self.subTest(new):
                self.assert_problem(message, migrations=self.edit(old, new))

    def test_unknown_field_warns(self):
        self.assert_problem("**Scopes** isn't a field", "warning", migrations=self.edit("**Scope:**", "**Scopes:**"))

    def test_no_migrations_warns(self):
        migrations = MIGRATIONS[: MIGRATIONS.index("## 3:")]
        self.assert_problem("has no migrations", "warning", migrations=migrations, stamp=None)

    def test_location(self):
        self.assert_problem("no SKILL.md", skill=False)

    def test_other_migrations_file_is_ignored(self):
        self.assertEqual(self.run_check(migrations="# Database\n", skill=False, stamp=None), ([], 0, 0))


class Stamp(Case):
    def edit(self, old, new):
        self.assertIn(old, STAMP)
        return STAMP.replace(old, new, 1)

    def test_valid_alone(self):
        self.assert_clean(migrations=None)

    def test_former_source(self):
        self.assert_clean(stamp=self.edit("new/demo", "old/demo"))

    def test_keys(self):
        for old, new, message in [
            ("stamp = 1", 'stamp = "1"', "needs an integer `stamp = 1`"),
            ("stamp = 1", "stamp = true", "needs an integer `stamp = 1`"),
            ("stamp = 1", "stamp = 2", "newer than this checker knows"),
            ('source = "https://example.com/new/demo"\n', "", "needs a `source`"),
            ("https://example.com/new/demo", "demo", "isn't a URL"),
            ("level = 3\n", "", "needs a `level`"),
            ("level = 3", "level = -1", "needs a `level`"),
            ("level = 3", "level = 1", "`deferred` lists 2, above `level` 1"),
            ("[2]", "2", "isn't an array of migration numbers"),
            ("[2]", '["2"]', "isn't an array of migration numbers"),
            ("[2]", "[0]", "isn't an array of migration numbers"),
            ("1 = ", "01 = ", "'01' isn't a migration number"),
            ("1 = ", '"+1" = ', "'+1' isn't a migration number"),
            ('"not wanted"', "true", "no reason as text"),
            ("deferred = [2]", "deferred = [2]\npieces = []", "`pieces` is outside"),
            ("deferred = [2]", "deferred = [2]\n[other]", "`other` is outside"),
            ("[declined]", "[broken", "isn't valid TOML"),
        ]:
            with self.subTest(new or f"no {old}"):
                self.assert_problem(message, migrations=None, stamp=self.edit(old, new))

    def test_own_key_must_be_a_table(self):
        stamp = STAMP[: STAMP.index("[declined]")] + "demo = 1\n"
        self.assert_problem("`demo` isn't a table", line=7, migrations=None, stamp=stamp)

    def test_lines(self):
        self.assert_problem("`source`", line=3, migrations=None, stamp=self.edit("https://example.com/new/demo", "x"))
        self.assert_problem("no reason", line=8, migrations=None, stamp=self.edit('"not wanted"', "1"))

    def test_warnings(self):
        for old, new, message in [
            ("# Written by demo. Edit `deferred` or `declined` by hand.\n", "", "should open with a comment"),
            ("[2]", "[2, 2]", "lists a migration twice"),
            ("[2]", "[1]", "both deferred and declined"),
        ]:
            with self.subTest(message):
                self.assert_problem(message, "warning", migrations=None, stamp=self.edit(old, new))

    def test_against_migrations(self):
        self.assert_problem("neither the `source` nor a former", stamp=self.edit("new/demo", "else/demo"))
        self.assert_problem("`level` is 4, but the newest migration is 3", stamp=self.edit("level = 3", "level = 4"))
        self.assert_problem("names 9, but the newest", stamp=self.edit("1 = ", "9 = "))

    def test_declined_above_level_is_allowed(self):
        self.assert_clean(stamp=self.edit("level = 3", "level = 2").replace("1 = ", "3 = "))

    def test_other_files_are_ignored(self):
        for text in ('level = "x"\n', "not toml"):
            with self.subTest(text):
                self.assertEqual(self.run_check(migrations=None, stamp=text), ([], 0, 0))

    def test_shipped_systems_file_must_be_a_stamp(self):
        self.assert_problem("needs an integer `stamp = 1`", stamp=self.edit("stamp = 1\n", ""))


class SpecExamples(Case):
    """The examples in SPEC.md obey its rules, together."""

    def test_examples(self):
        blocks = re.findall(
            r"^```(toml|markdown)\n(.*?)^```$", SPEC.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL
        )
        (stamp,) = [text for language, text in blocks if language == "toml"]
        header, entry = [text for language, text in blocks if language == "markdown"]
        stub = "- **Detect:** it is there.\n- **Apply:** put it there.\n"
        migrations = f"{header}\n## 4: Fourth\n\n{stub}\n{entry}\n## 2: Second\n\n{stub}\n## 1: Baseline\n"
        self.assertEqual(self.run_check(migrations=migrations, stamp=stamp, name="repo-setup"), ([], 1, 1))


class Command(Case):
    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = stamp_check.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.main(directory)[0], 2)
            agents = Path(directory, ".agents")
            agents.mkdir()
            stamp = agents / "demo.toml"
            stamp.write_text(STAMP, encoding="utf-8")
            self.assertEqual(
                self.main(directory)[:2], (0, "checked 0 migrations file(s), 1 stamp(s): 0 error(s), 0 warning(s)\n")
            )
            stamp.write_text(STAMP.partition("\n")[2], encoding="utf-8")
            self.assertEqual(self.main(directory)[0], 0)
            stamp.write_text(STAMP.replace("level = 3", 'level = "3"'), encoding="utf-8")
            code, out, _ = self.main(directory)
            self.assertEqual(code, 1)
            self.assertIn(".agents/demo.toml:4: error: the stamp needs a `level`", out)

    def test_not_a_directory(self):
        self.assertEqual(self.main("/nonexistent/stamp-check")[0], 2)

    def test_nested_checkouts_and_dependencies_are_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            for parent in ("node_modules/demo", "worktree"):
                skill = Path(directory, parent, "skill")
                skill.mkdir(parents=True)
                (skill / "SKILL.md").touch()
                (skill / "MIGRATIONS.md").touch()
            Path(directory, "worktree", ".git").touch()
            self.assertEqual(stamp_check.check(directory), ([], 0, 0))


if __name__ == "__main__":
    unittest.main()
