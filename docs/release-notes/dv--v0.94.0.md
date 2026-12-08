# dv — v0.94.0

Let dv:director-mode merge, and so publish, a routine dv release PR without asking David each
time in a repo whose AGENTS.md or CLAUDE.md (read through GitHub's API from the repository the
recorded `prepare` run used, at its default branch's commit) carries a
`Routine dv release: publish` line. It applies only after the Director verifies David's own yes to
that line's whole exact text, once the line has taken effect and its supervised first release is
past, and only when the PR passes fixed minimum gates the line can add to but never remove.
Everything else about a release still asks him.

Numbering: 0.94.0 is the next minor after 0.93.0, the higher of main's plugin.json version and the highest dv release or tag.
