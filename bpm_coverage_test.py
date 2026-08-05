#!/usr/bin/env python3
"""
BPM coverage test — checks how many of your songs GetSongBPM.com can find,
before you build anything bigger around it.

Setup:
1. Get a free API key: https://getsongbpm.com/api
2. Run:  export GETSONGBPM_API_KEY="your_key_here"
3. Edit the SONGS list below with 15-20 real songs from your playlist
   (mix old/new, mainstream/obscure — that's the point of this test)
4. Run:  python3 bpm_coverage_test.py

Output: prints a table + writes bpm_coverage_results.csv

Note: GetSongBPM's terms require a visible backlink to getsongbpm.com
in any app/tool you build using their data.
"""

import os
import sys
import csv
import time
import difflib
import urllib.parse
import requests

API_BASE = "https://api.getsongbpm.com"

SONGS = [
    ("Puppet", "I'm Here"),
    ("Felix Cartal", "Drifting Away"),
    ("Zara Larsson", "Never Forget You"),
    ("Hayden James", "Something About You - ODESZA Remix"),
    ("ODESZA", "Falls"),
    ("Gareth Emery", "Reckless"),
    ("The Revivalists", "Good Old Days"),
    ("Britny Lobas", "Be the One"),
    ("Tiësto", "Footprints"),
    ("Gracie Abrams", "Look at My Life"),
    ("Jonas Blue", "All Night Long"),
    ("sombr", "back to friends"),
    ("Sam Sparro", "Black & Gold - Radio Edit"),
    ("Clean Bandit", "Rather Be"),
    ("Dua Lipa", "Be the One - Netsky Remix"),
    ("Katy Perry", "Part Of Me"),
    ("Taylor Swift", "Electric Touch (feat. Fall Out Boy) (Taylor's Version)"),
    ("Taylor Swift", "The Man"),
]


def best_match(candidates, target_artist):
    """Pick the candidate whose artist name best matches target_artist."""
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    scored = []
    for c in candidates:
        artist_name = (c.get("artist", {}) or {}).get("name", "")
        score = difflib.SequenceMatcher(
            None, artist_name.lower(), target_artist.lower()
        ).ratio()
        scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def get_song_detail(session, api_key, song_id):
    resp = session.get(
        f"{API_BASE}/song/",
        params={"api_key": api_key, "id": song_id},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("song", {})


def lookup_bpm(session, api_key, artist, title):
    query = urllib.parse.quote_plus(title)
    try:
        resp = session.get(
            f"{API_BASE}/search/",
            params={"api_key": api_key, "type": "song", "lookup": query},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as e:
        return {"found": False, "error": str(e)}

    if isinstance(data, dict) and data.get("error"):
        return {"found": False, "error": data["error"]}

    candidates = data.get("search", []) or []
    if not candidates or isinstance(candidates, dict):
        return {"found": False, "error": None}

    match = best_match(candidates, artist)
    if not match:
        return {"found": False, "error": None}

    tempo = match.get("tempo")
    matched_artist = (match.get("artist", {}) or {}).get("name", "")
    matched_title = match.get("title", "")

    if not tempo and match.get("id"):
        try:
            detail = get_song_detail(session, api_key, match["id"])
            tempo = detail.get("tempo", tempo)
        except requests.RequestException as e:
            return {"found": False, "error": str(e)}

    return {
        "found": tempo is not None,
        "tempo": tempo,
        "matched_artist": matched_artist,
        "matched_title": matched_title,
        "error": None,
    }


def main():
    api_key = os.environ.get("GETSONGBPM_API_KEY")
    if not api_key:
        print("Set GETSONGBPM_API_KEY first:  export GETSONGBPM_API_KEY=your_key")
        sys.exit(1)

    session = requests.Session()
    results = []

    print(f"{'Artist':<22} {'Title':<32} {'Found':<7} {'BPM':<6} Matched to")
    print("-" * 95)

    for artist, title in SONGS:
        result = lookup_bpm(session, api_key, artist, title)
        found = result.get("found")
        bpm = result.get("tempo", "")
        matched = (
            f"{result.get('matched_artist','')} - {result.get('matched_title','')}"
            if found
            else (result.get("error") or "no match")
        )
        print(f"{artist:<22} {title:<32} {'YES' if found else 'no':<7} {str(bpm):<6} {matched}")

        results.append(
            {
                "artist": artist,
                "title": title,
                "found": found,
                "bpm": bpm,
                "matched_artist": result.get("matched_artist", ""),
                "matched_title": result.get("matched_title", ""),
            }
        )
        time.sleep(0.4)

    hits = sum(1 for r in results if r["found"])
    total = len(results)
    print("-" * 95)
    print(f"Coverage: {hits}/{total} ({hits/total*100:.0f}%)")
    print("Check the 'Matched to' column for wrong-song matches — title-only")
    print("search can match the wrong cover/artist when titles are common.")

    with open("bpm_coverage_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    print("\nFull results written to bpm_coverage_results.csv")


if __name__ == "__main__":
    main()
