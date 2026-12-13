# lcsc-cli

Unofficial, read-only CLI for LCSC component search, with a `compare` command for LCSC retail versus JLCPCB Assembly availability. No login, cart or order actions.

**LCSC stock** is what you can buy and hand-solder. **JLC assembly stock** is what JLCPCB's machines can place. They are separate catalogues and are not interchangeable.

## Install

Python 3.10+ standard library only; no dependencies.

Ask your agent:

> Download https://github.com/obionar/lcsc-cli and integrate it. Copy the executable to my chosen bin directory (default `~/.local/bin`) and the skill to `~/.agents/skills/lcsc-cli`.

Manual equivalent:

```bash
git clone https://github.com/obionar/lcsc-cli.git
cd lcsc-cli
BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR" "$HOME/.agents/skills/lcsc-cli"
cp lcsc-cli "$BIN_DIR/lcsc-cli"
chmod 755 "$BIN_DIR/lcsc-cli"
cp skill/lcsc-cli/SKILL.md "$HOME/.agents/skills/lcsc-cli/SKILL.md"
```

Set `BIN_DIR` to another `PATH` directory if desired. To update, pull and repeat the copies. There is no installer or agent auto-detection.

`compare` also needs [jlcpcb-parts-cli](https://github.com/obionar/jlcpcb-parts-cli) on `PATH`. Without it, the LCSC side still works and the JLC side is marked unknown.

## Commands

| Command | Purpose |
|---|---|
| `lcsc-cli search <keyword>` | Search LCSC by C-code, MPN or keyword |
| `search --min-stock N` | Drop low/no-stock results |
| `lcsc-cli compare <MPN>` | Compare JLC assembly and LCSC manual-buy availability |
| `lcsc-cli check [--timeout S]` | Check API/schema health |
| `lcsc-cli --version` | Print the tool version |

`--json` is global and goes before the subcommand. LCSC returns at most 50 records per search page, so `search -n` accepts 1–50.

### JSON output

Every JSON command returns the unified envelope:

```json
{
  "command": "search",
  "count": 47,
  "returned": 10,
  "items": [],
  "next": null,
  "meta": {"keyword": "AMS1117-3.3", "suggestions": []}
}
```

`count` is the source total before client-side filters, or `null` when unknown. `returned` is the filtered number of items in this response. `next` is `null` for these commands. Part items always contain `code`, `mpn`, `description`, `manufacturer`, `package`, `category`, `stock`, `tier`, `price_1`, `url`, `datasheet`, and `min_order` (null when absent). `check` puts canary checks in `items` and `PASS|WARN|FAIL` in `meta.status`.

`compare` uses the same envelope. Its `items` are `{catalog, part}` records for exact JLCPCB and LCSC matches; `meta` carries `keyword`, `jlc_assembly`, `lcsc_manual`, and the human-readable `verdict`.

### Examples

```bash
lcsc-cli search W25Q128JVSIQ
lcsc-cli compare CH32V003J4M6
lcsc-cli --json search AMS1117-3.3 | jq '.items[0].code'
lcsc-cli search "10k resistor"
```

Use full MPNs for exact results. Generic keywords can return category suggestions instead of products. JSON always uses the standard envelope; broad terms put categories in `meta.suggestions` and leave `items` empty.

`compare` accepts only exact, case-insensitive C-code or MPN matches as proof of availability. Fuzzy matches do not count. Companion failure means JLC availability is unknown, not unavailable, and exits `1`. If the three-page LCSC search cap is reached before all results are read, `compare` exits `2` with an availability-unknown error.

## Reliability and tests

Transient network errors get three attempts total. Payload anomalies produce clear errors. `check` tests AMS1117-3.3 → C6186 and returns `0` PASS, `1` WARN or `2` FAIL.

```bash
python3 -m unittest discover tests -v
```

Tests are offline and use minimal synthetic fixtures.

## Boundaries

Read-only and unofficial. Keep request volume modest; no login, cart, orders or account automation. Before operating this client for others, obtain LCSC's written approval or use an approved official API. This repository does not grant permission to redistribute vendor data.

License: GPL-3.0-only — see [LICENSE](LICENSE).
