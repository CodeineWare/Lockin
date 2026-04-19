# 📱 Personal AI SMS Assistant

Your own Tomo-style AI that texts you — built with Python, Claude, and Twilio.

---

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Get your API keys
- **Anthropic API key**: https://console.anthropic.com
- **Twilio**: Sign up at https://twilio.com → get a phone number (~$1/month)

### 3. Configure environment
```bash
cp .env.example .env
# Fill in your keys in .env
```

### 4. Expose your local server to the internet
Twilio needs a public URL to send incoming SMS to your app.
Use [ngrok](https://ngrok.com) (free):
```bash
ngrok http 5000
# Copy the https URL it gives you, e.g. https://abc123.ngrok.io
```

### 5. Point Twilio at your server
1. Go to https://console.twilio.com → Phone Numbers → your number
2. Under **Messaging**, set the webhook URL to:
   `https://abc123.ngrok.io/sms`
3. Save.

### 6. Run it
```bash
python app.py
```

Now text your Twilio number — you'll get a reply from Claude. 🎉

---

## Deploying (so you don't need ngrok running forever)

Cheapest options:
- **Railway** (https://railway.app) — free tier, very easy
- **Render** (https://render.com) — free tier
- **Fly.io** — free tier

Deploy your app there, set your environment variables in their dashboard,
and update the Twilio webhook URL to your deployed URL.

---

## Customising

- **Change the personality**: Edit `SYSTEM_PROMPT` in `app.py`
- **Change check-in times**: Edit the `cron` jobs at the bottom of `app.py`
- **Add more scheduled messages**: Copy the `add_job` pattern
- **Longer memory**: Increase the `limit` in `get_history()`
