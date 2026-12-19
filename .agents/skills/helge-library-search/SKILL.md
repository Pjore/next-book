---
name: helge-library-search
description: Search books by title or author and check live availability by city and library in the HelGe catalogue. Use for Gävle stadsbibliotek, Agnes kulturhus, or other HelGe libraries, including questions about copies, shelves, and whether a book is available.
---

# Search books and availability

Use the bundled deterministic Python script for public catalogue lookups.
No login, API key, third-party service, browser, or Python package is required
for normal searches. Requires Python 3.10 or newer.

## Run

Resolve `scripts/search.py` relative to this skill directory, regardless of
the shell's working directory. From the repository root:

```bash
python3 .agents/skills/helge-library-search/scripts/search.py \
  --title "Station elva" --author "Mandel" \
  --city "Gävle" --library "Agnes kulturhus"
```

- Supply `--title`, `--author`, or both. Each word is searched in its own
  title/author index; this is not an exact-title match.
- For a quick partial title search without an author, use
  `--title "liftarens guide" --catalogue-only`. This skips branch requests,
  sets `availability_checked: false`, and omits `holdings`. Remove
  `--catalogue-only` before using city, library or availability filters.
- Omit `--city` and `--library` to inspect all holdings for the selected records.
- `--city` matches the catalogue's municipality/organisation, not necessarily
  the branch's physical settlement. Use the Swedish name, such as Gävle.
- `--library` matches a case/accent-insensitive branch substring.
  Agnes / Agnes kulturhus and Gävle stadsbibliotek resolve to the catalogue
  branch **Gävle stadsbibliotek**, not every library in Gävle.
  These aliases filter at search time, so match counts and `--limit` apply
  to that branch. Other substrings are filtered after the catalogue search.
- Add `--available` to return only branches marked **Inne**.
- `--limit N` bounds inspected records (default 10, range 1-50). Only the
  first result page is inspected. Always report `truncated: true` as a partial
  search; never describe an empty partial search as proof of no availability.
  Narrow title/author queries when truncated.

The JSON includes the query, UTC check time, catalogue match count, records
checked, truncation flag, and books with edition metadata and source URLs.
Each holding includes city, catalogue branch name, raw status, tri-state
`available`, summed copy counts, and copy details (department, placement,
shelf and any due dates as returned by the catalogue).

Report each edition separately; a DAISY talking book is not a printed book.
`Inne` means currently on the shelf, not a guarantee it will remain available.
Unknown statuses produce `available: null`; do not call them available.
An empty complete result means no matching catalogue records/holdings under
these filters, not that the work does not exist.
Errors go to stderr with a nonzero exit status, never as empty success JSON.
Requests are serial and spaced 10.5 seconds apart; HTTP 429 retries honor `Retry-After` (up to
60 seconds per wait, two retries per request), with diagnostics on stderr.
Do not reserve books or access a patron account.

## When the catalogue changes

Load the `agent-browser` skill and use a fresh named session. Inspect the
public search form, open a result, then expand the municipality and branch.
Monitor network requests before/after these actions. Read
[the endpoint reference](references/endpoints.md) before changing the script.
Do not hardcode session cookies, record IDs, Wicket page IDs or branch indexes.
Never execute returned JavaScript; extract only the expected GET callback URL.
Keep monitoring scoped to public catalogue traffic; never capture account
credentials, cookies or patron requests.

## Validate

```bash
python3 -B -m unittest discover \
  -s .agents/skills/helge-library-search/scripts -p 'test_*.py'
```

Repeat the example search live after endpoint/parser changes. Compare the
edition, branch, status and copy counts with the browser, not just exit code.
