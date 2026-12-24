"""Check Bee Swarm Simulator once and send an email if the game page changed."""

import json
import os
import smtplib
import sys
import urllib.request
from email.message import EmailMessage
from pathlib import Path

UNIVERSE_ID = 601130232
API_URL = f"https://games.roblox.com/v1/games?universeIds={UNIVERSE_ID}"
GAME_URL = "https://www.roblox.com/games/1537690962"
STATE_FILE = Path(__file__).with_name("state.json")
FIELDS = ("updated", "name", "description")
USER_AGENT = "BeesmasNotifier/1.0"


def fetch_game():
    request = urllib.request.Request(API_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        games = json.load(response).get("data")
    if not games:
        raise RuntimeError("Roblox returned no game data")
    return {field: games[0].get(field) or "" for field in FIELDS}


def load_state():
    if not STATE_FILE.exists():
        return {}
    return json.loads(STATE_FILE.read_text(encoding="utf-8") or "{}")


def save_state(state):
    text = json.dumps(state, indent=2, ensure_ascii=False) + "\n"
    STATE_FILE.write_text(text, encoding="utf-8")


def shorten(text, limit):
    return text if len(text) <= limit else text[: limit - 3] + "..."


def send_email(game, headline, changed):
    sender = os.environ.get("GMAIL_ADDRESS", "").strip()
    password = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    if not sender or not password:
        raise RuntimeError("GMAIL_ADDRESS or GMAIL_APP_PASSWORD secret is missing")

    message = EmailMessage()
    message["Subject"] = headline
    message["From"] = sender
    # ALERT_TO is optional. Without it, the alert goes to your own Gmail.
    message["To"] = os.environ.get("ALERT_TO", "").strip() or sender
    message.set_content(
        f"{headline}\n\n"
        f"Game name: {game['name']}\n"
        f"What changed: {', '.join(changed)}\n"
        f"Last updated (UTC): {game['updated']}\n"
        f"Play: {GAME_URL}\n\n"
        f"{game['description']}\n"
    )

    # send_message raises an error if Gmail rejects the email.
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(sender, password)
        server.send_message(message)


def main():
    game = fetch_game()
    beesmas = "beesmas" in f"{game['name']} {game['description']}".lower()

    if os.environ.get("TEST_ALERT") == "true":
        send_email(game, "🧪 Test alert: your bot works!", ["nothing (test)"])
        print("Test email sent.")
        return

    old = load_state()
    changed = [field for field in FIELDS if old.get(field) != game[field]]

    if not changed:
        print("No change.")
        return

    if not old and not beesmas:
        # First run: just remember how the game looks right now.
        save_state(game)
        print("First run: saved the starting state.")
        return

    headline = (
        "🎄 BEESMAS ALERT: Beesmas is mentioned on the Bee Swarm Simulator page!"
        if beesmas
        else "🐝 Bee Swarm Simulator was updated."
    )
    send_email(game, headline, changed)
    # Saved only after Gmail accepts, so a failed alert is retried next run.
    save_state(game)
    print(f"Alert sent. Changed: {', '.join(changed)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Print the error type and message only, never your password.
        print(f"Error: {type(error).__name__}: {error}")
        sys.exit(1)
