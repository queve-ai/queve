# Contributing

## What a piece needs to be here

1. It is useful by itself, and a README says what it is for and how to use it.
2. It is in English: the code, the documents, the names and the messages of the commits.
3. It names no organization, machine nor person, and has no personal data, not even in its tests.
4. Its tests pass in a clean copy of the repository, without anything of anybody's machine.
5. The license of what it includes allows it, and is said.
6. It lives in one place. What was elsewhere is moved, not copied.

## Checks

```bash
uv run ruff check
uv run python engines-models/catalog.py
uv run pytest
```

The tests of the report in a browser need one: `uv run playwright install chromium`.

## Measures

`engines-models/README.md` says how to add a recipe and its measures. Write only what was measured, with its conditions. A figure without
the exact command that gave it is not accepted.
