# Setup — deploy the task API + Quill's Telegram reminders

This branch adds: CORS (so the Escape Velocity app can call the API), an optional
auth guard (`APP_TOKEN`), a Telegram reminder bot (`bot/quill_reminder.py`), and a
GitHub Actions cron that runs it (`.github/workflows/quill-reminders.yml`).

Do these once, in order. ~20 minutes.

## 1. Deploy the API (free + persistent)

**Recommended: Render (web) + Neon (Postgres) — both free, data persists.**
1. Create a free Postgres at **neon.tech** → copy its connection string.
2. At **render.com** → New → Blueprint → connect this repo. It reads `render.yaml`.
3. Set env var **`DATABASE_URL`** = your Neon string. Render auto-generates **`APP_TOKEN`** — copy it (you'll reuse it in steps 3 & 4).
4. Deploy. Your API base is `https://<name>.onrender.com`. Open `/docs` to confirm it's live.

*(Alt — Railway: you already have `railway.toml`/`Procfile`. New Project → deploy from repo → add a Postgres plugin (sets `DATABASE_URL`) → add an `APP_TOKEN` var. Costs ~$5/mo after trial credit.)*

> ⚠️ The API has no built-in login. **Set `APP_TOKEN`** so writes aren't open to anyone who finds the URL. Leave it unset only for local-only use.

## 2. Make the Telegram bot
1. In Telegram, message **@BotFather** → `/newbot` → name it (e.g. "Quill") → copy the **bot token**.
2. Message your new bot once ("hi"), then message **@userinfobot** → copy your numeric **chat id**.

## 3. Add GitHub repo secrets
Repo → Settings → Secrets and variables → Actions → New repository secret:
- `API_BASE` = `https://<name>.onrender.com`
- `TELEGRAM_BOT_TOKEN` = the BotFather token
- `TELEGRAM_CHAT_ID` = your chat id
- `APP_TOKEN` = the same value Render generated (omit if you left the API open)

## 4. Test it
Repo → **Actions** → "Quill deadline reminders" → **Run workflow**. You should get a Telegram message within ~30s (a calm "nothing burning" note if you have no due tasks). After that it runs automatically at **08:00 & 19:00 IST**.

## 5. Connect the Escape Velocity app
In the EV app's **Tasks** tab, set **API base** = your `API_BASE` and **App token** = `APP_TOKEN`. Tasks you add there now live in the same database Quill reads from.

---
### Tuning
- Reminder times / frequency: edit the `cron:` lines in `.github/workflows/quill-reminders.yml`.
- "Due soon" horizon: `DUE_WINDOW_DAYS` (default 2).
- Timezone for "today": `TZ_OFFSET_MIN` (default 330 = IST).
- Quill's lines: edit `line()` in `bot/quill_reminder.py`.
