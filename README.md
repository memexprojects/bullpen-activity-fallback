# bullpen-activity-fallback

Workaround for [BullpenFi/bullpen-cli-releases#23](https://github.com/BullpenFi/bullpen-cli-releases/issues/23):

`bullpen polymarket activity --type trade` fails entirely when the result window includes a Polymarket **combo/parlay** record (`isCombo: true` with empty `slug` / `outcome`).

This script reads directly from Polymarket's public **data-api** and returns normalized activity JSON, skipping or soft-handling combo rows instead of failing the whole request.

## Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

No Bullpen login required — public read-only endpoint.

## Usage

```bash
# Same wallet from issue #23
python fetch_activity.py \
  --address 0xc0df1962fe833018dca318301b3344a43a965974 \
  --type TRADE \
  --limit 10

# Include combo rows as typed partial records (default: skip)
python fetch_activity.py --address 0x... --limit 10 --include-combo

# Drop-in style for bots (stdout JSON only)
python fetch_activity.py --address 0x... --limit 20 --output json > activity.json
```

## Why this exists

| `--limit` | `bullpen polymarket activity` | This script |
|-----------|------------------------------|-------------|
| 5 | OK | OK |
| 10 | **Error** (combo at index 9) | OK — 9 normal trades + combo skipped or included |

Root cause: combo records use empty strings for fields the CLI deserializer likely treats as required.

## Publish as your own repo

```bash
cd contrib/bullpen-activity-fallback
git init && git add . && git commit -m "Initial activity fallback for Bullpen #23"
gh repo create memexprojects/bullpen-activity-fallback --public --source=. --push
```

Then link the repo URL in your comment on issue #23.

## License

MIT — unrelated to Bullpen; uses Polymarket's public data-api only.
