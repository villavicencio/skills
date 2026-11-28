# dv — v0.55.1

Patch release. Wording only. `dv:closeout` and `dv:director-mode` now say plainly that a
Director's acknowledgement of a closeout note has a line only for each item the Director decided
or forwarded to the Head by its own mail. It leaves out the line of any other item, it is still a
valid acknowledgement, and the closing session then mails that item to the Head. `dv:closeout`'s
"The acknowledgement" also names `dv:manager-mode`'s recommended-option check among the carve-outs
its `Answer` line goes by. No behaviour changes: `dv:director-mode`'s "A closeout item" already
told the Director to leave out the line of an item whose mail didn't return a message id with no
error, and `dv:closeout` already mailed each item the acknowledgement didn't take. The other
fourteen skills have no changes; their version moves to `0.55.1` only because the suite is
released as one plugin.

Numbering: 0.55.1 follows 0.55.0 (skills PR 135, merged).

Why: the two lines that ask for the acknowledgement still asked for "one line for each Qk", and
README's `dv:director-mode` and `dv:closeout` entries said it names each item as decided or as
forwarded. That contradicts "A closeout item", which has the Director leave out an item its own
mail didn't deliver so the closing session mails it. MergeWren raised this three times on skills
PR 125 (findings a5d4912#1, #3 and #4), declined there as wording for a later change (VIL-1243).

## Changed

- **`dv:closeout`, "Delivery".** The note's last line asks for one line only for each Qk under
  WAITING ON that the Director decided or forwarded to the Head by its own mail.
- **`dv:closeout`, "The acknowledgement".** A new sentence: an acknowledgement leaves out the line
  of an item the Director neither decided nor delivered by its own mail; it is still a valid
  acknowledgement, and the session then mails that item to the Head, as the paragraph after it
  says. The `Answer` bullet names `dv:manager-mode`'s recommended-option check among its
  carve-outs: on a question that is not a fix round, a decline, a merge, a delete or cutting
  scope, the line names the item's `Recommended:` option.
- **`dv:director-mode`, "Take closeout notes", the acknowledgement bullet.** It asks for one line
  only for each Qk under the note's WAITING ON that the Director decided or forwarded.
- **README.** The plugin table reads `0.55.1`. The `dv:director-mode` and `dv:closeout` entries say
  the acknowledgement names only the items the Director decided or forwarded, and that the session
  mails the Head each item it doesn't take, those it leaves out included.

## Not in this release

- `docs/release-notes/dv--v0.44.0.md`, which also says one acknowledgement line per Qk, stays as
  shipped.
- The other parts of the "Take closeout notes" acknowledgement bullet.
