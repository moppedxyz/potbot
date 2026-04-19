import argparse
import json
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

from potbot.bot import process
from potbot.extractor import extract
from potbot.log import DEFAULT_LOG_PATH, append_entry, utcnow_iso
from potbot.models import IncomingMessage, Participant
from potbot.participants import participants

log = logging.getLogger("potbot.cli")


def _setup_logging() -> None:
    logging.basicConfig(
        format="%(asctime)s %(name)s %(levelname)s: %(message)s",
        level=logging.INFO,
    )


def _repl(log_path: Path) -> None:
    me = Participant(jid="me", username="me", first_name="Me")
    print("potbot local REPL — type messages, Ctrl-D to quit.")
    for line in sys.stdin:
        text = line.rstrip("\n")
        if not text:
            continue
        incoming = IncomingMessage(chat_id="local", chat_title="local", sender=me, text=text)
        reply = process(incoming)
        members = participants.list("local")
        append_entry(_entry(text, me, members), log_path)
        if reply:
            print(f"bot> {reply.text}")


def _entry(text: str, me: Participant, members: list[Participant]) -> dict:
    member_rows = [{"jid": m.jid, "name": m.display} for m in members]
    return {
        "ts": utcnow_iso(),
        "chat": {"id": "local", "title": "local", "type": "repl"},
        "sender": {"jid": me.jid, "name": me.display},
        "members": member_rows,
        "text": text,
    }


def _extract_once(messages: list[str]) -> None:
    for msg in messages:
        result = extract(message=msg)
        row = {
            "message": msg,
            "is_expense": result.is_expense,
            "from_whom": result.from_whom,
            "to_whom": result.to_whom,
            "what": result.what,
            "price": result.price,
        }
        print(json.dumps(row, ensure_ascii=False))


def main(argv: list[str] | None = None) -> None:
    load_dotenv()
    _setup_logging()

    parser = argparse.ArgumentParser(prog="potbot")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("repl", help="local REPL (default)")
    sub.add_parser("wa", help="run the WhatsApp bot")

    ex = sub.add_parser("extract", help="run the DSPy extractor on one or more messages")
    ex.add_argument("messages", nargs="*", help="messages to classify; use '-' to read stdin")

    args = parser.parse_args(argv)

    if args.cmd == "wa":
        from potbot.whatsapp import run
        run()
    elif args.cmd == "extract":
        read_from_stdin = args.messages == ["-"]
        if read_from_stdin:
            stdin_messages = [ln.rstrip("\n") for ln in sys.stdin if ln.strip()]
            _extract_once(stdin_messages)
        else:
            _extract_once(args.messages)
    else:
        _repl(DEFAULT_LOG_PATH)


if __name__ == "__main__":
    main()
