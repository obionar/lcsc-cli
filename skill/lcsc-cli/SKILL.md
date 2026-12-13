---
name: lcsc-cli
description: LCSC.com component search plus JLC-vs-LCSC availability compare for hand-solder sourcing.
license: GPL-3.0-only
tool-version: 2.0.0
---

# lcsc-cli — LCSC component search from the terminal

Read-only CLI over LCSC's unofficial public search API. Single-file Python
3.10+ (stdlib only). It never logs in, never mutates anything. Use case: find
parts JLCPCB Assembly doesn't carry so they can be bought on LCSC and
hand-soldered.

## When to use

- A part is not available for JLCPCB Assembly, or the user asks where to
  source a component for manual purchase.
- Comparing JLC assembly availability vs LCSC manual buy in one shot.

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
- `compare` needs `jlcpcb-parts-cli` on PATH; without it, the LCSC side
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

## Compatibility

Personal-use tool; no customer or backward-compatibility guarantee. JSON shape
and flags may change between versions. Check `--version` before automation.

## Version check

This skill documents `lcsc-cli` **2.0.0** (`tool-version` above). Before
relying on the command contract, run `lcsc-cli --version`:

- **Match** → proceed.
- **Mismatch** → skill and tool have drifted apart; the command contract
  above may be wrong. Pull the source clone, copy its root `lcsc-cli` over the
  installed executable, and copy `skill/lcsc-cli/SKILL.md` over this skill.
  Then re-run `--version` and reload this skill. Do not guess how an unknown
  version behaves — old flags may be gone or renamed.

## Install or update

When the user asks you to download and integrate the tool, clone
`https://github.com/obionar/lcsc-cli.git` and copy these two artifacts:

- `lcsc-cli` → the user's chosen bin directory, default
  `~/.local/bin/lcsc-cli`; make it executable.
- `skill/lcsc-cli/SKILL.md` →
  `~/.agents/skills/lcsc-cli/SKILL.md`; create the directory first.

All functional code is in the single root executable. Do not duplicate it into
the skill, auto-detect agents, or write into other agent skill directories.
Repeat the same copies to update. Verify with `<chosen-bin>/lcsc-cli --version`.
When integrating a local source checkout, symlinks for the executable and
`SKILL.md` are also supported and keep updates automatic.

`compare` additionally needs the companion tool
[jlcpcb-parts-cli](https://github.com/obionar/jlcpcb-parts-cli) on PATH.
No API keys, no configuration needed.
