# AGENTS.md — lcsc-cli integration guide for AI agents

This file teaches a coding/automation agent (Hermes, OpenClaw, Claude Code,
etc.) how to use this tool correctly. Keep it in prompts as-is.

## What this tool is

Read-only CLI over LCSC's unofficial public search API. Single-file Python 3.10+
(stdlib only), no install beyond copy-to-PATH. It never logs in, never
mutates anything. Use case: find parts JLCPCB Assembly doesn't carry so they
can be bought on LCSC and hand-soldered.

## Command contract

```
lcsc-cli [--json] search <keyword> [--min-stock N] [-n N]
lcsc-cli [--json] compare <keyword>
lcsc-cli [--json] check [--timeout S]
```

- `--json` is **global and must precede the subcommand**.
- Exit codes: `0` success · `1` canary WARN or `compare` companion failure ·
  `2` API/payload error or canary FAIL. Stderr carries `error: <message>`
  (and `note:` for skipped JLC side).
- `compare` needs `jlcpcb-parts-cli` on `PATH`; without it, the LCSC side
  still works and a `note:` explains the skip.

## JSON output shape

All JSON commands return the unified envelope:

```json
{
  "command": "search",
  "count": 47,
  "returned": 10,
  "items": [
    {
      "code": "C6186",
      "mpn": "AMS1117-3.3",
      "description": "...",
      "manufacturer": "AMS",
      "package": "SOT-223",
      "category": "…",
      "stock": 250000,
      "tier": "lcsc",
      "price_1": 0.0467,
      "url": "https://www.lcsc.com/product-detail/C6186.html",
      "datasheet": null,
      "min_order": 1
    }
  ],
  "next": null,
  "meta": {"keyword": "AMS1117-3.3", "suggestions": []}
}
```

`count` is the source total before client-side filters; `returned` is the
filtered number of items in this response. Generic keywords leave `items` empty and put categories in
`meta.suggestions`. `check --json` uses the same envelope, with canary
checks in `items` and `PASS|WARN|FAIL` in `meta.status`.

`compare --json` puts exact matches in `items` as `{catalog, part}` records.
`meta` contains `keyword`, `jlc_assembly` (`status`, `available`, optional
`error`), `lcsc_manual` (`total`), and `verdict`. `available` is `null` when
the companion is missing or failed; fuzzy results never count as
availability. If the three-page LCSC cap is reached before all results are
read, `compare` exits `2` with an availability-unknown error instead of
reporting a false no-match.

## Semantics an agent must respect

- **Use full MPNs.** Ambiguous keywords return category suggestions, not
  products; treat an empty result as "refine the keyword", not "part absent".
- **Stock semantics differ**: LCSC `stock` = retail stock you can buy and
  hand-solder; JLC stock (from jlcpcb-parts-cli) = assembly-line stock. Never
  present them as interchangeable.
- The two C-code namespaces **collide**: C6186 is an LCSC product code and a
  JLCPCB part number — same part, different systems. When quoting a code,
  always say which catalog it belongs to.
- `min_order` is LCSC's minimum order quantity — matters for small prototypes.

## Safety boundaries (hard rules)

- Never attempt login, cart, order, or account flows.
- Modest request rates; no bulk crawling of the catalog.
- Payloads are volatile: treat any field as possibly missing.

## Integrating with an agent

The root `lcsc-cli` is the only functional code. The bundled skill at
`skill/lcsc-cli/SKILL.md` contains documentation only. When the user asks THIS
agent to download and integrate the tool:

1. Clone `https://github.com/obionar/lcsc-cli.git` into a source or temporary
   directory.
2. Copy `lcsc-cli` to the user's chosen bin directory, defaulting to
   `~/.local/bin/lcsc-cli`, and make it executable.
3. Copy only `skill/lcsc-cli/SKILL.md` to
   `~/.agents/skills/lcsc-cli/SKILL.md`, creating that directory first. Use a
   different skill destination only when the user explicitly requests one.
4. Verify the copied executable with `<chosen-bin>/lcsc-cli --version`.

Do not use `sudo`, auto-detect agents, or write into other agent skill
directories. Repeat the same copies to update an existing installation.

## Maintenance

- Tests: `python3 -m unittest discover tests` (offline fixtures).
- After an API change: create the smallest synthetic regression fixture; never
  commit raw vendor responses. Update `tests/fixtures/NOTES.md` and keep
  `check` canaries green.
