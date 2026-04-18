import logging
import mimetypes
import os
import tempfile
from pathlib import Path

from neonize.client import NewClient
from neonize.events import (
    ConnectedEv,
    MessageEv,
    OfflineSyncCompletedEv,
    OfflineSyncPreviewEv,
    PairStatusEv,
)
from neonize.proto.Neonize_pb2 import JID

from potbot import voice
from potbot.bot import process
from potbot.commands import COMMAND_RE
from potbot.extractor import extract
from potbot.log import DEFAULT_LOG_PATH, append_entry, utcnow_iso
from potbot.models import IncomingMessage, Participant
from potbot.participants import participants

log = logging.getLogger("potbot.wa")

SESSION_NAME = os.getenv("POTBOT_SESSION_NAME", "potbot-session")
LOG_PATH = Path(os.getenv("POTBOT_LOG_PATH", str(DEFAULT_LOG_PATH)))

client = NewClient(SESSION_NAME)
_online = False


def _jid_str(jid: JID) -> str:
    return f"{jid.User}@{jid.Server}"


def _unwrap(msg_ev: MessageEv):
    m = msg_ev.Message
    if m.ephemeralMessage.message.ByteSize() > 0:
        m = m.ephemeralMessage.message
    if m.viewOnceMessageV2.message.ByteSize() > 0:
        m = m.viewOnceMessageV2.message
    return m


def _message_text(msg_ev: MessageEv) -> str:
    m = _unwrap(msg_ev)
    return (
        m.conversation
        or m.extendedTextMessage.text
        or m.imageMessage.caption
        or m.videoMessage.caption
        or m.documentMessage.caption
        or ""
    )


def _ext_for_mime(mime: str, default: str) -> str:
    guessed = mimetypes.guess_extension(mime.split(";")[0].strip()) if mime else None
    return guessed or default


def _download_to_temp(msg_ev: MessageEv, suffix: str) -> Path | None:
    try:
        data = client.download_any(msg_ev.Message)
    except Exception:
        log.exception("download_any failed")
        return None
    if not data:
        return None
    fd, name = tempfile.mkstemp(prefix="potbot-", suffix=suffix)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return Path(name)


def _message_media(msg_ev: MessageEv) -> list[Path]:
    # Receipt-like attachments: images and documents. Fed into Attachments for the extractor.
    m = _unwrap(msg_ev)
    paths: list[Path] = []
    if m.imageMessage.ByteSize() > 0:
        suffix = _ext_for_mime(m.imageMessage.mimetype, ".jpg")
        p = _download_to_temp(msg_ev, suffix)
        if p:
            paths.append(p)
    elif m.documentMessage.ByteSize() > 0:
        name = m.documentMessage.fileName or ""
        suffix = Path(name).suffix or _ext_for_mime(m.documentMessage.mimetype, ".bin")
        p = _download_to_temp(msg_ev, suffix)
        if p:
            paths.append(p)
    return paths


def _message_voice(msg_ev: MessageEv) -> Path | None:
    m = _unwrap(msg_ev)
    if m.audioMessage.ByteSize() == 0:
        return None
    suffix = _ext_for_mime(m.audioMessage.mimetype, ".ogg")
    return _download_to_temp(msg_ev, suffix)


def _group_members(chat_jid_proto: JID) -> list[Participant]:
    try:
        info = client.get_group_info(chat_jid_proto)
    except Exception:
        log.exception("get_group_info failed for %s", _jid_str(chat_jid_proto))
        return []
    out: list[Participant] = []
    for p in info.Participants:
        has_user_jid = bool(p.JID.User)
        pjid = _jid_str(p.JID) if has_user_jid else _jid_str(p.PhoneNumber)
        display_name = p.DisplayName or None
        out.append(Participant(jid=pjid, first_name=display_name))
    return out


@client.event(ConnectedEv)
def on_connected(_client, _ev):
    log.info("connected as %s", _client.me.JID.User if _client.me else "<unknown>")


@client.event(PairStatusEv)
def on_pair(_client, ev):
    log.info("pair status: %s", ev)


@client.event(OfflineSyncPreviewEv)
def on_offline_preview(_client, ev):
    log.info("offline sync preview: %s queued; will be skipped", ev)


@client.event(OfflineSyncCompletedEv)
def on_offline_complete(_client, _ev):
    global _online
    _online = True
    log.info("offline sync complete; now listening to live messages")


_EMPTY_EXTRACTED = {
    "is_expense": None,
    "from_whom": None,
    "to_whom": None,
    "what": None,
    "price": None,
}


def _group_title(chat_jid_proto: JID) -> str | None:
    try:
        info = client.get_group_info(chat_jid_proto)
    except Exception:
        return None
    return info.GroupName.Name or None


@client.event(MessageEv)
def on_message(_client: NewClient, msg_ev: MessageEv) -> None:
    info = msg_ev.Info
    src = info.MessageSource

    if src.IsFromMe:
        return

    if not _online:
        log.debug("skip offline-replay message from %s", _jid_str(src.Sender))
        return

    chat_jid_proto = src.Chat
    sender_jid_proto = src.Sender
    chat_jid = _jid_str(chat_jid_proto)
    sender_jid = _jid_str(sender_jid_proto)
    is_group = bool(src.IsGroup)

    pushname = info.Pushname or None
    sender = Participant(jid=sender_jid, first_name=pushname)
    participants.upsert(chat_jid, sender)

    chat_title: str | None = None
    if is_group:
        fresh_members = _group_members(chat_jid_proto)
        for m in fresh_members:
            already_known = participants.has(chat_jid, m.jid)
            if not already_known:
                participants.upsert(chat_jid, m)
        chat_title = _group_title(chat_jid_proto)

    members = participants.list(chat_jid)
    text = _message_text(msg_ev)
    media_paths = _message_media(msg_ev)
    voice_path = _message_voice(msg_ev)
    voice_transcript = voice.transcribe(voice_path) if voice_path else ""
    if voice_transcript:
        text = (text + " " + voice_transcript).strip() if text else voice_transcript
    text_preview = text[:120]

    log.info(
        "wa_message chat=%s(title=%s,is_group=%s) sender=%s(%s) members=%d text=%r attachments=%d voice=%s",
        chat_jid, chat_title, is_group, sender.display, sender.jid, len(members),
        text_preview, len(media_paths), bool(voice_path),
    )

    incoming = IncomingMessage(
        chat_id=chat_jid, chat_title=chat_title, sender=sender, text=text,
        attachments=list(media_paths),
    )
    reply = process(incoming)

    stripped = text.strip()
    has_content = bool(stripped or media_paths)
    if not has_content:
        log.info("skip extract: empty text and no attachments")
        extracted = {**_EMPTY_EXTRACTED, "skipped": "empty"}
    elif stripped and COMMAND_RE.match(stripped):
        log.info("skip extract: command")
        extracted = {**_EMPTY_EXTRACTED, "skipped": "command"}
    else:
        try:
            log.info("extracting with dspy… attachments=%d", len(media_paths))
            result = extract(message=text, attachment_paths=media_paths or None)
            extracted = {
                "is_expense": result.is_expense,
                "from_whom": result.from_whom,
                "to_whom": result.to_whom,
                "what": result.what,
                "price": result.price,
            }
            log.info("extracted: is_expense=%r from_whom=%r to_whom=%r what=%r price=%r",
                     extracted["is_expense"], extracted["from_whom"],
                     extracted["to_whom"], extracted["what"], extracted["price"])
        except Exception:
            log.exception("extractor failed")
            extracted = {**_EMPTY_EXTRACTED, "error": "extractor_failed"}

    chat_type = "group" if is_group else "dm"
    member_rows = [{"jid": m.jid, "name": m.display} for m in members]
    entry = {
        "ts": utcnow_iso(),
        "chat": {"id": chat_jid, "title": chat_title, "type": chat_type},
        "sender": {"jid": sender.jid, "name": sender.display},
        "members": member_rows,
        "text": text,
        "extracted": extracted,
    }
    if media_paths:
        entry["attachments"] = [
            {"name": p.name, "size": p.stat().st_size} for p in media_paths
        ]
    if voice_path:
        entry["voice"] = {
            "name": voice_path.name,
            "size": voice_path.stat().st_size,
            "transcript": voice_transcript,
        }
    append_entry(entry, LOG_PATH)

    for p in [*media_paths, voice_path]:
        if p:
            try:
                p.unlink(missing_ok=True)
            except OSError:
                log.exception("failed to delete temp file %s", p)

    if reply:
        try:
            client.reply_message(reply.text, quoted=msg_ev)
        except Exception:
            log.exception("reply_message failed")


def run() -> None:
    log.info("starting potbot; session=%s (scan QR if first run)", SESSION_NAME)
    client.connect()
