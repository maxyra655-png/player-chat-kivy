import re

ADMIN_PASS = "admin123"
MUTE_SECONDS = 300  # 5 минут
BG_IMAGE_FILE = "bg.png"

FIREBASE_DB_URL = "https://player-chat-d1adc-default-rtdb.europe-west1.firebasedatabase.app"
POLL_INTERVAL = 2.0


def sanitize_key(nick: str) -> str:
    cleaned = re.sub(r"[.$#\[\]/]", "_", nick.strip().lower())
    return cleaned or "player"
