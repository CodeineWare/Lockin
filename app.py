import os
import sqlite3
from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
import anthropic
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# --- Clients ---
anthropic_client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
twilio_client = Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])

MY_PHONE   = os.environ["MY_PHONE_NUMBER"]    # e.g. +46701234567
TWILIO_NUM = os.environ["TWILIO_PHONE_NUMBER"] # your Twilio number

SYSTEM_PROMPT = """You are a personal AI assistant that lives in the user's texts.
You know their goals and help them stay on track. You're friendly, concise (this is SMS
— keep replies short), and occasionally proactively check in on their progress.
Remember what they've shared about themselves and refer back to it naturally."""


# ─────────────────────────────────────────────
# Database — stores conversation history
# ─────────────────────────────────────────────

DB_PATH = "messages.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                role      TEXT NOT NULL,   -- 'user' or 'assistant'
                content   TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

def save_message(role: str, content: str):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("INSERT INTO messages (role, content) VALUES (?, ?)", (role, content))

def get_history(limit: int = 30) -> list[dict]:
    """Return the last `limit` messages as a list of {role, content} dicts."""
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    # Reverse so oldest is first (Claude expects chronological order)
    return [{"role": r, "content": c} for r, c in reversed(rows)]


# ─────────────────────────────────────────────
# Claude helper
# ─────────────────────────────────────────────

def ask_claude(user_message: str | None = None, proactive_prompt: str | None = None) -> str:
    """
    Call Claude with full conversation history.
    - user_message:      a new message from you (normal reply flow)
    - proactive_prompt:  injected system nudge for scheduled check-ins
    """
    history = get_history()

    if user_message:
        history.append({"role": "user", "content": user_message})

    # For proactive messages, append a hidden system nudge as a user turn
    if proactive_prompt:
        history.append({"role": "user", "content": proactive_prompt})

    response = anthropic_client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=history,
    )
    return response.content[0].text


# ─────────────────────────────────────────────
# Twilio webhook — handles incoming SMS
# ─────────────────────────────────────────────

@app.route("/sms", methods=["POST"])
def sms_reply():
    incoming = request.form.get("Body", "").strip()
    print(f"[SMS IN] {incoming}")

    save_message("user", incoming)
    reply = ask_claude(user_message=incoming)
    save_message("assistant", reply)

    print(f"[SMS OUT] {reply}")
    resp = MessagingResponse()
    resp.message(reply)
    return str(resp)


# ─────────────────────────────────────────────
# Proactive check-ins (scheduled)
# ─────────────────────────────────────────────

def send_proactive_message(prompt: str):
    """Generate a check-in from Claude and send it to your phone."""
    message = ask_claude(proactive_prompt=prompt)
    save_message("assistant", message)
    twilio_client.messages.create(
        body=message,
        from_=TWILIO_NUM,
        to=MY_PHONE,
    )
    print(f"[PROACTIVE] {message}")


def morning_checkin():
    send_proactive_message(
        "It's morning. Send a friendly good-morning message, "
        "remind the user of any goals they've mentioned, and ask what they want to focus on today."
    )

def evening_checkin():
    send_proactive_message(
        "It's evening. Send a brief check-in asking how their day went "
        "and whether they made progress on anything they mentioned earlier."
    )


# ─────────────────────────────────────────────
# Start everything
# ─────────────────────────────────────────────

if __name__ == "__main__":
    init_db()

    scheduler = BackgroundScheduler()
    # Morning check-in at 08:00, evening at 20:00 (server local time)
    scheduler.add_job(morning_checkin, "cron", hour=8,  minute=0)
    scheduler.add_job(evening_checkin, "cron", hour=20, minute=0)
    scheduler.start()

    print("✅ Bot running. Waiting for texts...")
    app.run(port=5000, debug=False)
