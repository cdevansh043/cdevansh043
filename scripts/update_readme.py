"""Refreshes the auto-updating blocks in README.md. Standard library only."""
import json, os, re, urllib.request
from datetime import datetime, timezone

USER = "cdevansh043"

def get(url, token=None):
    headers = {"User-Agent": USER}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
        return json.load(r)

def repos():
    data = get(f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=20",
               os.getenv("GITHUB_TOKEN"))
    mine = [r for r in data if not r["fork"] and r["name"] != USER][:4]
    return "\n".join(f"- [{r['name']}]({r['html_url']}) · {r['pushed_at'][:10]}" for r in mine)

def f1():
    now = datetime.now(timezone.utc)
    # This season first; after the finale, look at next year's calendar.
    for year in (now.year, now.year + 1):
        races = get(f"https://api.jolpi.ca/ergast/f1/{year}.json")["MRData"]["RaceTable"]["Races"]
        for race in races:
            start = datetime.fromisoformat(f"{race['date']}T{race.get('time', '00:00:00Z')}".replace("Z", "+00:00"))
            if start > now:
                days = (start.date() - now.date()).days
                when = "**race day!**" if days == 0 else f"in **{days} day{'s' if days != 1 else ''}**"
                return f"🚥 Next Grand Prix: **{race['raceName']}** {when} ({race['date']})"
    return "🏁 Off season. Waiting for the new calendar."

def replace(text, tag, body):
    pattern = rf"(<!--{tag}:start-->).*?(<!--{tag}:end-->)"
    return re.sub(pattern, lambda m: f"{m[1]}\n{body}\n{m[2]}", text, flags=re.S)

def main():
    with open("README.md", encoding="utf-8") as f:
        text = f.read()
    for tag, build in (("REPOS", repos), ("F1", f1)):
        try:
            text = replace(text, tag, build())
        except Exception as e:  # keep the old block if an API is down
            print(f"{tag} skipped: {e}")
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(text)

if __name__ == "__main__":
    main()
