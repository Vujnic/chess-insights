import json
import time
from pathlib import Path

import requests

BASE_URL = "https://api.chess.com/pub/player"
USER_AGENT = "chess-insights (username: vuja03)"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def _get_json(url):
    headers = {"User-Agent": USER_AGENT}
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()

    return response.json()


def get_archives(username):
    data = _get_json(f"{BASE_URL}/{username}/games/archives")

    return data["archives"]


def get_games(archive_url):
    data = _get_json(archive_url)

    return data["games"]

def download_all(username):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    archives = get_archives(username)

    for url in archives:
        year, month = url.split("/")[-2:]
        path = RAW_DIR / f"{year}-{month}.json"

        if path.exists() and url != archives[-1]:
            continue

        games = get_games(url)
        path.write_text(json.dumps(games))
        print(f"{year}-{month}: {len(games)} partija")
        time.sleep(1)



if __name__ == "__main__":
    download_all("vuja03")