# dv — v0.63.2

Patch release. One parenthetical in `dv:director-mode`'s "Take closeout notes" now states the
standing-yes rule that `dv:closeout` has had since dv 0.50.0. The other fifteen skills have no
behaviour changes; their version moves to `0.63.2` only because the suite is released as one
plugin.

Numbering: 0.63.2 follows 0.63.0 (skills PR 144, merged). Open PRs hold 0.61.2 (skills PR 142),
0.62.0 (PR 136), 0.63.1 (PR 143), 0.64.0 (PR 145), 0.67.0 (PR 147) and 0.68.0 (PR 148). If a
version above 0.63.2 merges first, this version is picked again at the merge, since a release can't
go below the highest one.

Why: dv 0.50.0 (skills PR 131) lets `dv:closeout` take a standing yes of mine as the answer to
the removal question when it covers every listed loss, with the note's `Standing yes for` lines
quoting my words. `dv:director-mode`'s bullet still said closeout skips the removal question when
"a standing yes of mine covers the losses I accepted before the note". A Director reading that
could expect a per-note acceptance that closeout no longer asks for. MergeWren raised it as a low
finding on PR 131, which declined it because another open PR was editing `dv:director-mode`
(VIL-1263).

## Changed

- **`dv:director-mode`, "Take closeout notes", the bullet that starts "With a Head, closeout asks
  no removal question at all".** The parenthetical changes, and nothing else in the bullet:
  - Before: "(or a standing yes of mine covers the losses I accepted before the note)"
  - Now: "(or a standing yes of mine covers every listed loss, as the note's `Standing yes for`
    lines quote it)"
  It now matches `dv:closeout`'s "The probe's peer has the note" bullet and its Step 2, "A
  standing yes for the losses".
- **`plugins/dv/skills/director-mode/scripts/head_wait.py`.** Its `VERSION` reads `0.63.2`, as
  `tooling/evals/test_head_wait.py` requires.
- **README**: the plugin table reads `0.63.2`.

## Not in this release

- `dv:closeout`'s "losses I accepted only in this session with no standing yes" (a different
  rule) and `docs/release-notes/dv--v0.53.0.md`, which quotes the old phrase as history.

## Checked

- `! grep -q "losses I accepted before the note" plugins/dv/skills/director-mode/SKILL.md` exits 0
  (it did not at `22360f6`).
- `python3 tooling/test_release_plugins.py` and `agentskills validate plugins/dv/skills/director-mode`
  pass, and both version-parity checks pass at `0.63.2`.

Not live-checked: the change is wording only.
