# Contributing to Open Toontown: Anywhere

This fork holds the game and server code for [Toontown: Anywhere](https://github.com/lPuffyy/toontown-anywhere). The full contributor guide,
with the environments and the release flow, is in that repository:
**[CONTRIBUTING.md](https://github.com/lPuffyy/toontown-anywhere/blob/main/CONTRIBUTING.md)**. The parts that matter for this repository:

- **Branch from `anywhere`** (the default branch) and open your pull request into `anywhere`. One topic per branch.
- **A merge into `anywhere` is on its way to players.** The dev server updates itself within minutes of a merge, and the live server pulls
  `anywhere` every night at 04:00 Central. Test your change before you open the pull request, and play it on dev the same day it merges.
- **`etc/toon.dc` and `etc/otp.dc`**: any change alters the DC hash, which must match between the server and the client pack. Mention it in
  the pull request and keep DC changes in as few pull requests as you can.
- **`otpy/`** replaces the compiled `libotp` and `libtoontown`. Behaviour that differs from the original C++ is a bug; say which behaviour
  you matched and how you checked.
- **No game files**: models, textures and sounds are Disney's and come from the separate resources repository.
- **No classic characters** (Mickey and friends), no secrets, and no player data in logs, issues or pull requests.
- Work in progress that should not reach players yet (for example the Acorn Lane street, branch `acorn-lane`) lives on its own branch,
  not on `anywhere`.

Parts of this code are adapted from Toontown Infinite (AGPL-3.0); see [NOTICE.md](NOTICE.md).
