"""The website's merged-PR Game News feed, cached for offline native sign-in."""
import datetime
import json
from pathlib import Path
import re
import time
import urllib.request


def load(data_dir):
    cache = Path(data_dir) / 'website_news.json'
    cached = None
    try:
        cached = json.loads(cache.read_text())
        if time.time() - cached['at'] < 600:
            return cached['items']
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        items = []
        for repo, base in (('open-toontown-anywhere', 'anywhere'), ('toontown-anywhere', 'main')):
            url = 'https://api.github.com/repos/lPuffyy/%s/pulls?state=closed&base=%s&sort=updated&direction=desc&per_page=20' % (repo, base)
            req = urllib.request.Request(url, headers={'User-Agent': 'TTAnywhere-iOS', 'Accept': 'application/vnd.github+json'})
            with urllib.request.urlopen(req, timeout=8) as response:
                rows = json.load(response)
            for row in rows:
                if not row.get('merged_at'):
                    continue
                text = ' '.join(l for l in (row.get('body') or '').splitlines() if not re.search('generated with|co-authored-by', l, re.I))
                text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
                text = re.sub(r'\s+', ' ', re.sub(r'[#*`>_]', '', text)).strip()
                date = datetime.datetime.fromisoformat(row['merged_at'].replace('Z', '+00:00'))
                items.append(dict(at=row['merged_at'], date=date.strftime('%B %d, %Y'),
                                  by=row.get('user', {}).get('login', ''), title=row['title'],
                                  body=text[:180] + ('…' if len(text) > 180 else ''), url=row['html_url']))
        items = sorted(items, key=lambda row: row['at'], reverse=True)[:15]
        if not items:
            raise ValueError('No news available')
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(at=time.time(), items=items)))
        tmp.replace(cache)
        return items
    except Exception:
        if isinstance(cached, dict) and isinstance(cached.get('items'), list):
            return cached['items']
        try:
            data = json.loads((Path(__file__).parents[1] / 'ui_bundled/website/news.json').read_text())
            return data if isinstance(data, list) else data.get('items', [])
        except (OSError, ValueError, AttributeError):
            return []
