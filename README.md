# potbot

A WhatsApp bot that logs shared expenses from natural-language messages.
It pairs to WhatsApp Web via [neonize](https://github.com/krypton-byte/neonize),
uses [DSPy](https://github.com/stanfordnlp/dspy) to extract payer / recipient /
item / price from each message, and appends everything to a JSONL log.

## Install

```bash
uv sync
cp .env.example .env   # then edit API keys + session name
```

## Run

```bash
potbot          # local REPL — type messages, see classifier + extractor output
potbot wa       # WhatsApp bot (scan QR code on first run)
potbot extract "kupil som pivo za 3"
echo "obed 15" | potbot extract -
```

Equivalent: `python -m potbot`, `python -m potbot wa`, etc.

## Layout

```
potbot/
├── cli.py          # argparse entry point (repl, wa, extract)
├── whatsapp.py     # neonize client + message handler
├── bot.py          # process() — per-message dispatch
├── classifier.py   # cheap regex fallback
├── extractor.py    # DSPy signature + extract()
├── commands.py     # slash commands (/expenses, ...)
├── participants.py # per-chat roster
├── log.py          # JSONL append / read
└── models.py       # dataclasses
```

## Notes

- The session file's name equals `POTBOT_SESSION_NAME` (default `potbot-session`).
  Do not commit it — it contains WhatsApp auth material.
- `conversation_log.jsonl` also holds message content; keep it private.
