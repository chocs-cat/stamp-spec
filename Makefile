.PHONY: check lint links python test self

RUFF = uvx ruff@0.17.3
# The oldest Python stamp-check supports, with the package installed as users get it.
RUN = uv run --no-project --isolated --python 3.11 --with-editable .

# Everything CI runs.
check: lint links python test self

lint:
	npx markdownlint-cli2 "**/*.md"

links:
	git ls-files --cached --others --exclude-standard '*.md' ':!CHANGELOG.md' | xargs -n1 npx markdown-link-check -q -c .markdown-link-check.json

python:
	$(RUFF) check .
	$(RUFF) format --check .

# Fetches the plugins tests/plugins.toml pins into .cache/ on the first run.
test:
	$(RUN) python -m unittest discover -s tests

self:
	$(RUN) stamp-check .
