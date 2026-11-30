import feedparser

FEEDS = ["https://weworkremotely.com/categories/remote-programming-jobs.rss"]

def fetch_jobs():
    result = []
    for url in FEEDS:
        feed = feedparser.parse(url)
        for item in feed.entries:
            result.append({"id": item.get("id") or item.get("link"), "title": item.get("title", ""), "company": "", "location": "Remote", "description": item.get("summary", ""), "url": item.get("link", ""), "source": "We Work Remotely", "posted_at": item.get("published", "")})
    return result
