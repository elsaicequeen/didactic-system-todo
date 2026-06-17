#!/usr/bin/env python3
"""
Quill — deadline reminder bot for the didactic-system-todo API.

Reads tasks from the deployed FastAPI app, finds anything overdue / due soon,
and DMs you on Telegram in Quill's voice (the tsundere risk-analyst from the
Escape Velocity app). Designed to run on a GitHub Actions cron.

Env (set as GitHub Actions secrets/vars):
  API_BASE            e.g. https://your-app.onrender.com   (required)
  TELEGRAM_BOT_TOKEN  from @BotFather                       (required)
  TELEGRAM_CHAT_ID    your chat id (@userinfobot)           (required)
  APP_TOKEN           if the API is guarded (optional)
  OWNER               task owner filter (default: Anish)
  DUE_WINDOW_DAYS     "due soon" horizon in days (default: 2)
  TZ_OFFSET_MIN       minutes east of UTC for "today" (default: 330 = IST)
"""
import os
import sys
import datetime as dt
from urllib import request as urlrequest, parse, error
import json

API_BASE = os.environ.get("API_BASE", "").rstrip("/")
BOT = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
APP_TOKEN = os.environ.get("APP_TOKEN", "")
OWNER = os.environ.get("OWNER", "Anish")
WINDOW = int(os.environ.get("DUE_WINDOW_DAYS", "2"))
TZ_OFFSET = int(os.environ.get("TZ_OFFSET_MIN", "330"))  # IST


def today_local():
    return (dt.datetime.utcnow() + dt.timedelta(minutes=TZ_OFFSET)).date()


def get_json(url, headers=None):
    req = urlrequest.Request(url, headers=headers or {})
    with urlrequest.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def parse_due(s):
    if not s:
        return None
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def fetch_tasks():
    headers = {"X-App-Token": APP_TOKEN} if APP_TOKEN else {}
    qs = parse.urlencode({"owner": OWNER, "done": "false"})
    return get_json(f"{API_BASE}/api/tasks?{qs}", headers)


def send(text):
    payload = parse.urlencode({
        "chat_id": CHAT, "text": text, "parse_mode": "HTML", "disable_web_page_preview": "true",
    }).encode()
    req = urlrequest.Request(f"https://api.telegram.org/bot{BOT}/sendMessage", data=payload)
    with urlrequest.urlopen(req, timeout=30) as r:
        return r.status


# --- Quill voice, by urgency ---
def line(kind):
    import random
    L = {
        "head": ["Status check. Numbers, not feelings.", "Desk review. Sit up.", "Your deadlines, since you clearly won't look."],
        "overdue": ["These are <b>overdue</b>. Every day late is compounding the wrong way:",
                    "<b>Overdue.</b> I'm not angry, I'm— yes, I'm angry. Fix these:"],
        "today": ["Due <b>today</b> — do them before you touch anything fun:", "On the clock <b>today</b>:"],
        "soon": [f"Due within {WINDOW} days — get ahead of them:", "Coming up — no surprises allowed:"],
        "frog": ["🐸 Your frog — eat it first, before the day eats you:", "🐸 The one that matters most today:"],
        "clear": ["Nothing overdue, nothing burning. …Acceptable. Don't get comfortable.",
                  "Clear board. Good. Now go re-price your labour instead of refreshing the portfolio."],
    }
    # deterministic-ish without external state: vary by day
    return L[kind][today_local().toordinal() % len(L[kind])]


def fmt(t):
    due = parse_due(t.get("due_date"))
    when = f" <i>({due.isoformat()})</i>" if due else ""
    pri = {1: "🔴", 2: "🟠", 3: "🔵", 4: "⚪"}.get(t.get("priority", 4), "⚪")
    proj = t.get("project") or "Inbox"
    return f"{pri} {t.get('title','(untitled)')}{when}  ·  <i>{proj}</i>"


def main():
    missing = [k for k, v in {"API_BASE": API_BASE, "TELEGRAM_BOT_TOKEN": BOT, "TELEGRAM_CHAT_ID": CHAT}.items() if not v]
    if missing:
        print("Missing env:", ", ".join(missing), file=sys.stderr)
        sys.exit(1)

    today = today_local()
    soon_cut = today + dt.timedelta(days=WINDOW)
    tasks = [t for t in fetch_tasks() if not t.get("done")]

    overdue, due_today, soon, frogs = [], [], [], []
    for t in tasks:
        if t.get("is_frog"):
            frogs.append(t)
        d = parse_due(t.get("due_date"))
        if d is None:
            continue
        if d < today:
            overdue.append(t)
        elif d == today:
            due_today.append(t)
        elif d <= soon_cut:
            soon.append(t)

    if not (overdue or due_today or soon or frogs):
        send(f"<b>Quill</b>\n{line('clear')}")
        print("clear — sent calm note")
        return

    parts = [f"<b>Quill</b> — {line('head')}", ""]
    if frogs:
        parts.append(line("frog"))
        parts += [fmt(t) for t in frogs]
        parts.append("")
    if overdue:
        parts.append(line("overdue"))
        parts += [fmt(t) for t in sorted(overdue, key=lambda x: x.get("priority", 4))]
        parts.append("")
    if due_today:
        parts.append(line("today"))
        parts += [fmt(t) for t in sorted(due_today, key=lambda x: x.get("priority", 4))]
        parts.append("")
    if soon:
        parts.append(line("soon"))
        parts += [fmt(t) for t in sorted(soon, key=lambda x: (parse_due(x.get("due_date")) or today))]
    msg = "\n".join(parts).strip()
    send(msg)
    print(f"sent: {len(overdue)} overdue, {len(due_today)} today, {len(soon)} soon, {len(frogs)} frog")


if __name__ == "__main__":
    main()
