---
name: lcsc-cli
description: LCSC.com component search plus JLC-vs-LCSC availability compare for hand-solder sourcing.
license: GPL-3.0-only
tool-version: 1.2.0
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
- Exit codes: `0` success · `1` canary WARN · `2` API/payload error or canary
  FAIL. Stderr carries `error: <message>` (and `note:` for skipped JLC side).
- `compare` needs `jlcpcb-parts-cli` on PATH; without it, the LCSC side
  still works and a `note:` explains the skip.

## JSON output shape

`search --json` emits an array of part objects:

```json
{
  "code": "C6186",
  "mpn": "AMS1117-3.3",
  "description": "...",
  "manufacturer": "AMS",
  "package": "SOT-223",
  "category": "…",
  "stock": 250000,
  "price_1": 0.0467,
  "min_order": 1,
  "url": "https://www.lcsc.com/product-detail/C6186.html",
  "tier": "lcsc"
}
```

`compare --json` emits
`{"keyword", "jlc_assembly": {"status", "available", "best", "error"?},
"lcsc_manual": {"total", "best"}}`. `available` is `null` when the companion
is missing or failed; fuzzy results never count as availability.

**Generic keywords** (e.g. `10k resistor`): the LCSC API answers broad terms
with category suggestions, not parts. Text mode then prints the matching
categories with product counts and a refine hint; `--json` emits
`{"keyword", "total", "parts": [], "suggestions": [{"category",
"products"}]}` instead of a bare empty array. Exact keywords keep the plain
part-array contract in both modes.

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

## Version check

This skill documents `lcsc-cli` **1.2.0** (`tool-version` above). Before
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

`compare` additionally needs the companion tool
[jlcpcb-parts-cli](https://github.com/obionar/jlcpcb-parts-cli) on PATH.
No API keys, no configuration needed.
