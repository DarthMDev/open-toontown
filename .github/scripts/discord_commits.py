"""Posts a push to a Discord channel, crediting the author.

Plain commits get one embed each (author's name and avatar). A merged pull request gets ONE embed, "Merged #N: title", credited to the
PR's author (found through the GitHub API); the PR's own commits are folded into it instead of posted again. Works for merge commits,
squash merges and rebase merges.

Reads the push event from $GITHUB_EVENT_PATH (commit and PR text is untrusted: only ever read as data here), the webhook from
$DISCORD_WEBHOOK and the token from $GITHUB_TOKEN. Set DRY_RUN=1 to print the payloads instead of sending them."""
import json
import os
import re
import urllib.request

event = json.load(open(os.environ['GITHUB_EVENT_PATH'], encoding='utf-8'))
repo = event['repository']
branch = event['ref'].split('/', 2)[-1]
commits = [c for c in event.get('commits', []) if c.get('distinct', True)]
if not commits:
    print('nothing to post')
    raise SystemExit(0)


def api(path):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'commit-feed'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    req = urllib.request.Request('https://api.github.com/repos/%s%s' % (repo['full_name'], path), headers=headers)
    return json.load(urllib.request.urlopen(req, timeout=20))


def clip(text, n):
    text = (text or '').strip()
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'


def pr_of(commit):
    """The merged PR this commit belongs to, or None. Uses the API; falls back to the message of a merge or squash commit."""
    try:
        for pr in api('/commits/%s/pulls' % commit['id']):
            if pr.get('merged_at'):
                return pr
    except Exception as e:
        print('PR lookup failed for %s: %s' % (commit['id'][:7], e))
    m = re.match(r'Merge pull request #(\d+) from ([^/\s]+)/', commit['message']) or re.search(r'\(#(\d+)\)\s*$', commit['message'].split('\n')[0])
    if m:
        user = m.group(2) if m.lastindex == 2 else None
        return {'number': int(m.group(1)), 'title': None, 'user': {'login': user} if user else None,
                'html_url': '%s/pull/%s' % (repo['html_url'], m.group(1))}
    return None


def author_of(c):
    a = c.get('author') or {}
    return a.get('name') or a.get('username') or 'unknown', a.get('username')


embeds = []
merged = {}                                          # PR number -> (pr, commit that merged it)
for c in commits:
    is_merge = c['message'].startswith(('Merge pull request', 'Merge branch', 'Merge remote-tracking')) or re.search(r'\(#\d+\)\s*$', c['message'].split('\n')[0])
    pr = pr_of(c) if is_merge else None
    if pr and pr['number'] not in merged:
        merged[pr['number']] = (pr, c)
folded = set()
for number, (pr, mc) in merged.items():
    try:
        folded |= {x['sha'] for x in api('/pulls/%d/commits?per_page=100' % number)}
    except Exception as e:
        print('could not list the commits of #%d: %s' % (number, e))
    folded.add(mc['id'])

for number, (pr, mc) in merged.items():
    user = (pr.get('user') or {}).get('login')
    title = pr.get('title') or mc['message'].partition('\n')[2].strip() or mc['message'].partition('\n')[0]
    body = clip(pr.get('body'), 300) if pr.get('body') else ''
    merger = author_of(mc)[0]
    embed = {
        'author': {'name': user or merger},
        'title': clip('Merged #%d: %s' % (number, title), 250),
        'url': pr.get('html_url') or mc['url'],
        'description': body,
        'color': 0x57F287,
        'footer': {'text': '%s · %s · merged by %s' % (repo['name'], branch, merger)},
        'timestamp': mc.get('timestamp'),
    }
    if user:
        embed['author']['icon_url'] = 'https://github.com/%s.png' % user
        embed['author']['url'] = 'https://github.com/%s' % user
    embeds.append(embed)

for c in commits:
    if c['id'] in folded:
        continue
    if c['message'].startswith(('Merge pull request', 'Merge branch', 'Merge remote-tracking')):
        continue
    title, _, body = c['message'].partition('\n')
    name, user = author_of(c)
    embed = {
        'author': {'name': name},
        'title': clip(title, 250),
        'url': c['url'],
        'description': clip(body, 400),
        'color': 0x5865F2,
        'footer': {'text': '%s · %s · %s' % (repo['name'], branch, c['id'][:7])},
        'timestamp': c.get('timestamp'),
    }
    if user:
        embed['author']['icon_url'] = 'https://github.com/%s.png' % user
        embed['author']['url'] = 'https://github.com/%s' % user
    embeds.append(embed)

if not embeds:
    print('nothing to post')
    raise SystemExit(0)

hook = os.environ.get('DISCORD_WEBHOOK', '')
for i in range(0, len(embeds), 10):                  # Discord takes at most 10 embeds per message
    payload = {'username': 'GitHub', 'embeds': embeds[i:i + 10], 'allowed_mentions': {'parse': []}}
    if os.environ.get('DRY_RUN') == '1' or not hook:
        print(json.dumps(payload, indent=1))
        continue
    req = urllib.request.Request(hook, json.dumps(payload).encode(), {'Content-Type': 'application/json', 'User-Agent': 'commit-feed'})
    urllib.request.urlopen(req, timeout=20).read()
