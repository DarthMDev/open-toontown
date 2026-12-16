#!/usr/bin/env python3
"""Finds open pull requests that have not been reviewed yet and reviews each with .github/scripts/claude_review.py.

This is the fallback for the `pull_request_target` trigger, which GitHub blocks on public repositories unless an Actions policy allows
it (see docs/OPERATIONS.md). It runs on a schedule from the default branch, so it needs no special event. Like claude_review.py it only
reads the pull request through the GitHub API (it never checks out or runs the pull request's code) and only posts a comment.

A pull request counts as reviewed when any comment on it contains MARK (the footer claude_review.py adds). It is reviewed once; push
more commits and run "Claude review" by hand (Run workflow) if you want it looked at again.
Needs ANTHROPIC_API_KEY, GITHUB_TOKEN and REPO (owner/name); BASES is a comma-separated list of base branches to cover.
"""
import json, os, subprocess, sys, urllib.request, datetime

REPO = os.environ["REPO"]
BASES = [b.strip() for b in os.environ.get("BASES", "").split(",") if b.strip()]
MARK = "Read-only: nothing was run."
MAX_PER_RUN = int(os.environ.get("MAX_PER_RUN", "3"))
MAX_AGE_DAYS = int(os.environ.get("MAX_AGE_DAYS", "7"))
GH = "https://api.github.com/repos/%s" % REPO


def gh(path):
    req = urllib.request.Request(GH + path, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


now = datetime.datetime.now(datetime.timezone.utc)
todo = []
for pr in gh("/pulls?state=open&per_page=50"):
    n = pr["number"]
    if pr.get("draft") or (BASES and pr["base"]["ref"] not in BASES):
        continue
    updated = datetime.datetime.fromisoformat(pr["updated_at"].replace("Z", "+00:00"))
    if (now - updated).days > MAX_AGE_DAYS:
        continue
    comments = gh("/issues/%d/comments?per_page=100" % n)
    if any(MARK in (c.get("body") or "") for c in comments):
        continue
    todo.append(n)

print("open pull requests still to review: %s" % (todo or "none"))
failed = 0
for n in sorted(todo)[:MAX_PER_RUN]:
    env = dict(os.environ, PR=str(n))
    if subprocess.run([sys.executable, ".github/scripts/claude_review.py"], env=env).returncode != 0:
        failed += 1
sys.exit(1 if failed else 0)
