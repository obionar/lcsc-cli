# Synthetic fixture notes

These files are minimal fabricated payloads, not recorded vendor responses.
They preserve only the shapes needed for parser and regression tests.

- `search_ams1117.json` models two regulator search results and unordered
  price tiers.
- `search_stm32f407.json` models one microcontroller result.

When upstream behavior changes, add the smallest synthetic fixture that
reproduces it. Do not commit raw API responses, headers, cookies, account data,
or vendor datasets.
