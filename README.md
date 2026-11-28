# OpenCode reel tools

Three OpenCode slash commands for turning messy Instagram reel chat text into clean URLs and service order lines, plus the Python parsers behind them.

## Commands

| Command | What it does |
| --- | --- |
| `/extract` | Pulls reel URLs out of messy chat text, strips tracking params, reports total / unique / duplicate counts. |
| `/vfmt` | Builds a service order: `service | url | quantity`, with a random quantity per reel inside a range (default 800–1500). |
| `/lfmt` | Builds service order lines: `service | quantity | url`, fixed or ranged quantity (default 10–15). |

All three follow a "fresh input" rule: only the text from the current invocation is processed; stale temp files are never reused.

## Install

Copy these directories into any OpenCode project:

```sh
cp -r .opencode /path/to/your/project/
```

Requires `python3` (standard library only — no pip packages).

Commands live in `.opencode/commands/`, parsers in `.opencode/scripts/`.

## Usage

In an OpenCode session:

```text
/extract <paste the messy chat text with reel URLs>
/vfmt <service id, quantity range, then the reel text>
/lfmt <service id, quantity, then the reel text>
```

The commands first ask two quick questions (output style / quantity range and how to handle duplicates), then print a report card plus a copy-ready code block.

## Scripts (CLI)

The parsers also run directly:

```sh
python3 .opencode/scripts/extract_urls.py input.txt
python3 .opencode/scripts/vfmt.py --service-id 1348 --qty 200-500 input.txt
python3 .opencode/scripts/lfmt.py --service-id 4526 --qty-fixed 10 input.txt
```

Useful flags: `--ids`, `--csv`, `--keep-dupes`, `--balanced`, `--seed N`.
