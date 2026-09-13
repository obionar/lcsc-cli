# lcsc-cli

**Unofficial, read-only CLI for LCSC.com component search**, plus a `compare`
command that shows LCSC vs JLCPCB-Assembly availability in one shot. Not
affiliated with LCSC or JLCPCB.

## Why this exists

When you prototype with JLCPCB Assembly, the economical workflow is: design
the board around JLC-assemblable parts where possible; for anything JLC won't
assemble, buy it on LCSC and hand-solder it onto the working prototype.
(Large batches can later go through JLC's special-request sourcing.)

Two stock numbers trip everyone up: **LCSC stock** is what *you* can buy and
solder; **JLC stock** is what *their machines* can place. They are not
interchangeable. `compare` shows both sides, clearly labelled, in one query.

## Install

Python 3.10+ standard library only — no pip, no venv, no dependencies.

```bash
git clone https://github.com/obionar/lcsc-cli.git
cd lcsc-cli && ./install.sh
```

This installs the CLI to `~/.local/bin`. To also install the bundled
agent skill (`skill/lcsc-cli/SKILL.md`, AgentSkills-compatible), pass your
agent's skills dir explicitly: `./install.sh --skill-dir ~/.claude/skills`
— skills are never auto-installed into every agent found; each agent
integrates the skill itself when you ask it to. `--uninstall` removes
both. Manual CLI-only alternative:

```bash
cp lcsc-cli/lcsc-cli ~/.local/bin/
chmod +x ~/.local/bin/lcsc-cli
```

`compare` additionally needs the companion tool
[jlcpcb-parts-cli](https://github.com/obionar/jlcpcb-parts-cli) on `PATH`
for the JLC side; without it, `compare` still shows the LCSC side and notes
the skip on stderr.

`compare` requires an exact, case-insensitive C-code or MPN match. Fuzzy
search results are never presented as proof of availability. If the companion
tool fails, JLC availability is reported as `UNKNOWN` and the command exits 1;
a genuine exact no-match is reported as unavailable.

### Install as an agent skill

If you use an AI agent with shell access (Hermes, OpenClaw, Claude Code, …),
paste the repository URL into the agent chat and ask it to install the tool
as a skill, e.g.:

> https://github.com/obionar/lcsc-cli — install this as a skill:
> copy the script to ~/.local/bin (chmod +x), read AGENTS.md and follow it.

`AGENTS.md` contains everything the agent needs: command contract, JSON
output shape, and boundaries.

## Commands

| command | what it does |
|---|---|
| `lcsc-cli search <keyword>` | LCSC catalog: C-code, MPN, package, stock, price@1, min order |
| `search --min-stock N` | drop low/no-stock hits |
| `lcsc-cli compare <MPN>` | side-by-side: JLC assembly (tier, stock, price) vs LCSC manual buy, with a verdict |
| `lcsc-cli check` | canary probe for API/schema drift (exit 0/1/2 = PASS/WARN/FAIL) |
| `--json` (global, before subcommand) | machine-readable output |
| `--version` | print version |

LCSC returns at most 50 records per search page, so `search -n` accepts values
from 1 through 50.

### Examples

```bash
lcsc-cli search W25Q128JVSIQ
lcsc-cli compare CH32V003J4M6
lcsc-cli --json search AMS1117-3.3 | jq '.[0].code'
lcsc-cli search "10k resistor"   # generic keyword → shows matching categories + counts
```

### Tips

- **Use the full MPN.** Ambiguous keywords (e.g. `W25Q128`) return category
  suggestions, not products; `W25Q128JVSIQ` returns the parts. Generic
  keywords now print the matching LCSC categories with product counts and a
  refine hint instead of a bare "No results." (in `--json` mode:
  `{"keyword", "total", "parts": [], "suggestions"}`).
- LCSC stock = what you can buy and solder yourself. JLC stock = what their
  machines can place. Not interchangeable — `compare` labels them clearly.

## Anomaly detection (`check`)

The API is unofficial and can change silently. Transient network errors are
retried 3× with backoff; schema-level anomalies fail fast with a clear
message; `check` probes a known-answer part (AMS1117-3.3 → C6186) and returns
exit `0` PASS / `1` WARN / `2` FAIL — suitable for cron watchdogs.

## Tests

```bash
python3 -m unittest discover tests -v
```

Offline only — minimal synthetic JSON fixtures, no live requests or
redistributed vendor payloads.

## Boundaries

Read-only and unofficial: no login, no cart/order automation, modest request
rates, no bulk catalog crawling. LCSC can change the endpoint at any time;
`check` tells you when that happened.

Before publishing or operating this client for others, obtain LCSC's written
approval or migrate it to an approved official API integration. This
repository does not grant permission to use or redistribute vendor data.

## Related tools

- **[jlcpcb-parts-cli](https://github.com/obionar/jlcpcb-parts-cli)** —
  companion tool: JLCPCB parts search, Basic-first tier selection. Required
  on `PATH` for the JLC side of `compare`.

## License

GPL-3.0-only — see [LICENSE](LICENSE).
