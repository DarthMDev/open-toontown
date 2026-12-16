# Review rules for pull requests into `anywhere`

You review for the maintainer, who decides what merges. Be specific and brief. Report only things you can point to in the diff.
Mark each finding **Must fix**, **Should fix** or **Note**, with file and line. If the change looks fine, say so in two lines.

## What this repository is
Game and server code for Toontown: Anywhere (an Open Toontown fork). A merge into `anywhere` reaches the dev server within minutes
and the live server at 04:00 Central the same night. Treat every change as going to players.

## Check these first
1. **DC files** (`etc/toon.dc`, `etc/otp.dc`): any change alters the DC hash. Say so. Check new fields have matching `set`/`get`
   methods and the right `required`/`broadcast`/`ram` keywords, that a field made `required` is always sent by the AI side, and
   that the description says the server must update before the client pack.
2. **Python 3.9**: the live server runs 3.9. Flag syntax or library calls newer than 3.9 (match statements, `X | Y` types at runtime,
   `str.removeprefix` is fine, `zip(strict=)` is not).
3. **Distributed objects**: `sendUpdate`/`b_set...` argument types and counts must match the DC. Flag a method the DC names that
   the class lacks.
4. **`otpy/`**: replaces compiled C++. Behaviour that differs from the original is a bug.
5. **Anything slow in a per-frame or per-packet path**, and anything that can raise during login or district start-up.
6. **Typed whispers, chat, filters**: no raw player text may reach other players unfiltered; no player data in logs.
7. **Forbidden**: no game art/sound/model files; no secrets or tokens; no classic characters (Mickey and friends).
8. **Conflicts with merged work**: say if the change touches the same lines as a recent change.

## Do not
- Do not praise at length, restate the diff, or list style nits.
- Do not claim you ran or tested anything. You only read the diff.
- Do not approve, request changes, or merge.

## Format
One comment, headed `Claude review (read-only, nothing was run)`, then: a one-line summary, the findings by severity, and a
last line `DC change: yes/no`.
