"""Check Bee Swarm Simulator once and alert Discord if the game page changed."""

import json
import os
import sys
import urllib.request
from datetime import datetime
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


def discord_time(iso_text):
    """Turn Roblox's timestamp into one Discord shows in your local time."""
    try:
        moment = datetime.fromisoformat(iso_text.replace("Z", "+00:00")[:19] + "+00:00")
    except ValueError:
        return iso_text or "unknown"
    return f"<t:{int(moment.timestamp())}:F>"


def send_discord(game, headline, changed, ping):
    webhook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not webhook:
        raise RuntimeError("DISCORD_WEBHOOK_URL secret is missing")

    payload = {
        "content": f"@everyone {headline}" if ping else headline,
        "allowed_mentions": {"parse": ["everyone"] if ping else []},
        "embeds": [
            {
                "title": shorten(game["name"] or "Bee Swarm Simulator", 256),
                "url": GAME_URL,
                "color": 0xF5B301,
                "description": shorten(game["description"], 1000),
                "fields": [
                    {"name": "What changed", "value": ", ".join(changed)},
                    {"name": "Last updated", "value": discord_time(game["updated"])},
                ],
            }
        ],
    }
    request = urllib.request.Request(
        webhook,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    # urlopen raises an error if Discord rejects the message.
    with urllib.request.urlopen(request, timeout=30):
        pass


def main():
    game = fetch_game()
    beesmas = "beesmas" in f"{game['name']} {game['description']}".lower()

    if os.environ.get("TEST_ALERT") == "true":
        send_discord(game, "🧪 Test alert: your bot works!", ["nothing (test)"], False)
        print("Test alert sent.")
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
        "🎄 Beesmas is mentioned on the Bee Swarm Simulator page!"
        if beesmas
        else "🐝 Bee Swarm Simulator was updated."
    )
    send_discord(game, headline, changed, beesmas)
    # Saved only after Discord accepts, so a failed alert is retried next run.
    save_state(game)
    print(f"Alert sent. Changed: {', '.join(changed)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Print the error type and message only, never the webhook URL.
        print(f"Error: {type(error).__name__}: {error}")
        sys.exit(1)
