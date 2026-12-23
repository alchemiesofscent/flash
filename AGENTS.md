# Repository Guidelines

## Project Structure & Module Organization
`docs/` is the deployable static site for GitHub Pages. Keep UI assets there: `docs/index.html`, `docs/css/styles.css`, and ES module files in `docs/js/`. Generated vocabulary JSON lives in `docs/data/`.

`scripts/` contains the Python data pipeline: `build_lexicon.py`, `build_vocab.py`, and `validate_data.py`. Source TEI XML belongs in `texts/`; use openly licensed texts only and record their origin in `texts/README.md`. Lexicon source and generated lookup data live under `data/lexica/` and `data/lexicon/`. Treat `docs/data/*.json` and `data/lexicon/lsj_shortdefs.json` as generated artifacts.

## Build, Test, and Development Commands
Install Python dependencies with:

```bash
pip3 install -r requirements.txt
```

Run the site locally:

```bash
python3 -m http.server -d docs
```

Build or refresh lexicon data:

```bash
python3 scripts/build_lexicon.py
```

Generate vocab JSON from a TEI source:

```bash
python3 scripts/build_vocab.py texts/<work_id>.xml
```

The output is named after the file, so `<work_id>` becomes the work's ID. The two Perseus files now in `texts/` keep their Perseus names; `build_vocab.py` has not been run on their layout (see `texts/README.md`).

Validate generated output before committing:

```bash
python3 scripts/validate_data.py docs/data/tlg0059004.json
```

## Pipeline Notes
- Run scripts from the repository root: `build_vocab.py` imports its sibling `stop_words.py` through `scripts/`.
- Run `build_lexicon.py` once before `build_vocab.py`; it downloads the Perseus LSJ XML into `data/lexica/` (git-ignored, large) and builds `data/lexicon/lsj_shortdefs.json`.
- `build_vocab.py` writes `docs/data/<work_id>.json` and updates `docs/data/works.json`, the index the frontend reads. No API key is needed.
- `python3 scripts/resource_contexts.py texts/<source>.xml docs/data/<work_id>.json` replaces the example sentences of an existing vocab file with the same passages from an open TEI text, keeping IDs, definitions and translations. Add `--check` to verify without writing.
- Optional: `python3 scripts/enrich_definitions.py docs/data/<work_id>.json` adds `context_definition` and `contexts[].translation` through the Claude API. It needs `ANTHROPIC_API_KEY` and the `anthropic` package; `--dry-run` previews without API calls, `--force` re-enriches every word. The frontend works without these fields.

## Coding Style & Naming Conventions
Use 4-space indentation in Python and 2-space indentation in JS/CSS to match the existing files. Prefer `snake_case` for Python functions and files, `camelCase` for JavaScript functions, and descriptive flat module names such as `questions.js` or `storage.js`. Keep browser code framework-free and modular; keep script entry points runnable from the repository root.

## Testing Guidelines
There is no formal automated test suite yet. The minimum bar is: run `validate_data.py` on changed JSON output and manually verify the affected flow in a local browser session. For pipeline changes, test with a real XML file from `texts/` and confirm regenerated data lands in `docs/data/`.

## Commit & Pull Request Guidelines
Follow a simple imperative style for commits, for example: `Add section reference support to vocab builder`. Keep subjects under 72 characters and group related code and generated data in the same change only when they must ship together.

PRs should include a short description, the commands run for validation, and screenshots for visible UI changes. If a PR changes generated JSON, note the source file and script used to regenerate it.
