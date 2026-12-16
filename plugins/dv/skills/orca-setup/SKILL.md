---
name: orca-setup
description: "Write, test, and ship an Orca setup script (orca.yaml scripts.setup) for a repo, so every new Orca worktree starts ready to work: submodules checked out, gitignored local files copied in, dependencies installed, and no change to state other checkouts or the machine depend on (shared caches excepted). Covers where Orca reads the file from, its parser's format, the env vars it passes, plain-process setup (the standard: a `Worktree setup: plain process` line, so a Director's start runs setup with no terminal and saves its result), an end-to-end test through a real Orca worktree before merge, a shell-start prompt that can swallow Orca's setup command, and why not to write an archive script that deletes things. Use when the user asks for an Orca setup script, a worktree setup hook, or orca.yaml, when adding a repo to Orca, or when new Orca worktrees come up missing files, dependencies or submodules."
license: Apache-2.0
metadata:
  author: villavicencio
  version: "0.110.0"
---

# /orca-setup — An Orca setup script that works the first time

Orca runs a repo's **setup script** once in each worktree it creates, before you work there.
Its job is whatever git doesn't do for a fresh checkout: submodules and dependencies. Orca
copies gitignored local files itself, from the paths `.worktreeinclude` lists (Step 3). Done
well, an agent launched into a new worktree can run the project's checks straight away.

Origin: villavicencio/dotfiles#225 (2026-10-18 to 10-21). Most facts below came from reading
the Orca app bundle, not from docs, so Step 0 re-checks the ones that matter.

## First step: dv-latest-check

Before anything else, check that the dv this skill was loaded from is the latest stable release
(a `--plugin-dir` development copy passes at or above it). Pass the base directory the client
gave when it loaded this skill (Claude Code: "Base directory for this skill"; Codex: the
directory of this SKILL.md), never a newer path found on disk now:

```bash
python3 -I "<base directory>/../../scripts/dv_latest_check.py" "<base directory>"
```

It calls `gh`, so it needs network access (in a Codex sandbox, run it with network allowed). If
the script is gone because an update removed the loaded copy, run the newest
`…/dv/<version>/scripts/dv_latest_check.py` in the same plugin cache, still passing this base
directory. Run this check alone, in a tool call of its own. Let it complete and read its first
line before sending any dv-dependent action, and start any dv-dependent write only in a later
tool call. Quote the first line; no `dv-latest-check:` line counts as `not verified`. After your
own villavicencio/skills PR merged (one this session merged, at the head it checked, or, in a
Manager session, its own PR), add `--pr <its number>`.

On `current`, go on. On `patch-behind` (only patch releases are newer) or `own-release` (the
newer release came from your `--pr` PR's merge, with no release between), go on up to your next
seam: `dv:handoff`, `dv:closeout`, a merge, or the end of the ticket; on `own-release`, the
Manager whose PR it is goes on until its `dv:closeout` completes. There, hold dv-dependent
actions until a fresh session loads the new dv (re-invoking a skill does not reload):
`dv:handoff` and `dv:closeout` run to completion on this copy first, and a merge waits for the
reload. On `stale` (any other newer release, such as a minor or major one from another merge)
or `not verified` (the check can't run or read a version), hold every dv-dependent action (each
step of this skill, and any commit, push, merge, hire, closeout, or Linear, GitHub or Orca write
that dv's rules govern) and say why in that line's words; work that doesn't depend on dv can
continue, and turning a mode `off` is never held. On `stale` only, two things are not held, so
that what only this session knows is saved before the reload: `dv:handoff` through writing
`HANDOFF.md` and its shared-store copy, with its commit and push of `HANDOFF.md` on the default
branch held; then, with a verified Director (`dv:manager-mode`, "Highlights"), one line to it:
that this session is held on stale dv, with the loaded and latest versions, the PR it owns (if
any), and the uncommitted `HANDOFF.md` and its shared-store path, so the successor or the
Director can commit it after a reload. While a dv mode stays on, run the check again before each
later dv-dependent action.

## Step 0 — Resolve the CLI and re-check Orca's behavior

Use the executable the `orca-cli` skill resolves (`orca` on macOS; never bare `orca` on Linux
outside an Orca terminal, which is the GNOME screen reader). Then confirm the facts this skill
depends on still hold for the installed version:

```bash
c=$(orca worktree create --help) || { echo "FAILED: orca worktree create --help"; exit 1; }
r=$(orca worktree rm --help) || { echo "FAILED: orca worktree rm --help"; exit 1; }
# Match the flag where the Options list starts a line with it, not anywhere in the text.
for f in --setup --base-branch; do
  printf '%s\n' "$c" | grep -qE -- "^[[:space:]]+$f([[:space:]]|$)" || { echo "MISSING: worktree create $f"; exit 1; }
done
for f in --force --delete-branch --run-hooks; do
  printf '%s\n' "$r" | grep -qE -- "^[[:space:]]+$f([[:space:]]|$)" || { echo "MISSING: worktree rm $f"; exit 1; }
done
orca repo show --repo id:<repoId> --json | jq .result.repo.hookSettings
```

If it prints `FAILED` or `MISSING`, the CLI didn't answer or a flag is gone or renamed: stop
and re-derive before writing anything. Step 4's real test is the final check either way.

## Step 1 — Find what a fresh worktree is missing

Compare the main checkout with a worktree made from the default branch. Check each of these:

| Gap | How to see it | Usual fix in setup |
|---|---|---|
| Submodules | `git submodule status` lines starting `-` | `git submodule update --init <path>` |
| Gitignored local files (`.env`, `.claude/settings.local.json`, machine-local tool config) | `git -C <main> ls-files -o -i --exclude-standard` | none: list each path in `.worktreeinclude` and Orca copies it (Step 3) |
| Dependencies, virtualenvs | the project's own install step | `pnpm install`, `uv venv` + `uv pip install`, … |
| Git hooks | nothing: hooks live in the shared `.git/hooks` | none |

Skip per-session files such as `HANDOFF.md`: each worktree should start its own.

## Step 2 — Rule out anything other checkouts depend on

The script runs unattended in every new worktree, so it must not change state that other
checkouts or the machine depend on. **Shared caches are fine** and intended: uv's
`~/.cache/uv` and managed Pythons, pnpm's store, npm's cache. They're add-only and shared by
design, and a per-worktree cache would only make every new worktree download everything
again. Never:

- **Run an installer that links into `$HOME`** (Dotbot, Stow, a dotfiles `./install`). The
  links would point into the worktree and dangle once it's removed.
- **Migrate or seed a shared database, bind a fixed port, or register a launchd/systemd job.**
- **Start a tool whose first launch rewrites tracked files** (Neovim's lazy.nvim rewrites
  `lazy-lock.json`).
- **Run `git submodule deinit`.** In a linked worktree it unsets `submodule.<name>.*` in the
  config every checkout shares, so the main checkout's submodule reads as uninitialized. Repair:
  `git -C <main> submodule init <path>`.

Write each rule the repo needs into its `CLAUDE.md`/`AGENTS.md` too, next to the script.

## Step 3 — Write `orca.yaml`, and list local files in `.worktreeinclude`

Put `orca.yaml` at the repo root, so it's versioned. The other place for it, the repo settings
in Orca's UI, is local and untracked. **Format:** Orca's parser isn't full YAML. Keys under
`scripts:` take two spaces and every script line takes four, as in Orca's own template:

```yaml
scripts:
  setup: |
    set -eu
    cd "$ORCA_WORKTREE_PATH"
    PATH="$HOME/.local/bin:$PATH"   # for tools the script needs that a plain process's PATH may lack (Process, below)
    git submodule update --init <path>
    # then the project's install step: pnpm install, uv venv + uv pip install, …
```

- **Env:** `ORCA_ROOT_PATH` is the main checkout and `ORCA_WORKTREE_PATH` the new worktree.
  `ORCA_WORKSPACE_NAME` is set too.
- **Process:** Orca writes the script to its own `setup-runner.sh` and executes it, so
  `set -e` can't affect the user's shell. On macOS, Orca 1.4.257 writes it to
  `.git/worktrees/<name>/orca/setup-runner.sh` and types `bash <that path>` into an
  interactive shell in a terminal tab titled "Setup" (observed 2026-11-17, and in the app
  bundle; on hal on 2026-12-05 UTC it was `bash -lc 'bash <that path>; …'`). So the script
  runs under bash, not `sh`, and gets the interactive shell's PATH (nvm's `node`, say). A
  prompt that shell shows at start can swallow the typed command (Gotchas). Plain-process setup
  (Step 3b) runs the same script under bash with the calling session's environment, not an
  interactive shell's, so set `PATH` in the script for each tool it needs from a directory the
  interactive shell adds.
- **Failures:** under `set -e`, a command inside `a && b` or an `if` condition doesn't stop
  the script. Handle those failures explicitly.
- **Nothing to set up?** If a fresh worktree needs only local files, write no `orca.yaml` at
  all.

**Local files go in `.worktreeinclude`, not the script.** Orca copies them itself: in 1.4.235
its worktree-create pipeline runs `copy_worktreeinclude` before `prepare_setup`, whether or
not setup runs (found in orcad's server bundle, 2026-10-23). It's the same file
`claude --worktree` reads. What Orca's copy does:

- It reads `.worktreeinclude` from the **main checkout**, not the new worktree, so an entry
  takes effect once it's in the main checkout, not on a branch.
- It takes **literal file or directory paths only**: one per line, with comments and blank lines
  allowed. A line with `*`, `?` or a leading `!` is skipped with a warning in Orca's log, so
  write each path out.
- It copies an entry only if the path exists in the main checkout and `git check-ignore` says
  it's ignored. Ignore each one in the repo's own `.gitignore`: a machine-level rule
  (`core.excludesFile`) works on your machine and silently skips the copy on any other.
- It skips entries over its copy budget and logs a warning.

Don't script the copy as well. The script would duplicate Orca's copy and race both it and the
agent Orca starts with the worktree, which can write `.claude/settings.local.json` while setup
runs. villavicencio/hal-bench#1 spent three review rounds hardening a scripted copy (temp file
and `ln`, then an `O_EXCL` create) before it turned out Orca had already copied the files.

## Step 3b — Make setup a plain process (the standard)

A repo whose `orca.yaml` has a `scripts.setup` opts in to plain-process setup: add a line that
starts `Worktree setup: plain process` to its `AGENTS.md` or `CLAUDE.md` at the repo root, and
say there what the start does (villavicencio/skills's `AGENTS.md` has one to copy). Then
`dv:director-mode`'s ordinary start (step 2b's plain-setup start) creates the worktree with
Orca's setup skipped and runs `scripts.setup` with
`plugins/dv/skills/director-mode/scripts/plain_setup.py`: under bash after `set -e`, in the
worktree, with no input, no terminal and no model. It starts the Manager only once setup
passed, so no Setup tab is opened and no shell prompt can take the command (Gotchas).

- **The line.** The Director's start runs `plain_setup.py`'s `gate` on the main checkout, which
  reads the line from that checkout's `AGENTS.md` and `CLAUDE.md`, so a line added on a branch
  takes effect once it is merged. A list marker (`-`, `*`, `+`, `1.` or `1)`) may come first, and `plain process` must be followed by
  the end of the line, a space, or one of `.,;:(`. Every `Worktree setup:` line in the two files
  must say `plain process`: one with another value, or a file that can't be read, turns it off,
  and the start runs Orca's own setup.
- **The `orca.yaml` shape it reads.** Blank and comment lines; `scripts:` at column 0, once; one
  key under it, `setup: |` or `setup: |-`, indented with spaces; the script, each line indented
  further than that key; then blank and comment lines to the end. Indentation is spaces only,
  and the script doesn't start with a `#!` line. A setup script in any other form is
  `SETUP: NOT RUN`, so a repo that opts in can't use another `orca.yaml` key (`defaultTabs`,
  `setupAgentStartupPolicy`, …). A start whose setup doesn't pass creates the worktree and
  starts no Manager.
- **What it runs with.** The calling session's environment, less two families: every `ORCA_`
  variable but seven that hold this host's values (`ORCA_APP_VERSION`, `ORCA_VERSION`,
  `ORCA_CLI_BIN_DIR`, `ORCA_CLI_COMMAND`, `ORCA_USER_DATA`, `ORCA_USER_DATA_PATH`,
  `ORCA_CLAUDE_PROFILE_POINTER`), and Claude Code's session variables (`CLAUDE_CODE_*`,
  `CLAUDECODE`, `CLAUDE_PID`, `CLAUDE_EFFORT`, `CLAUDE_AGENT_SDK_VERSION`, `AI_AGENT`). Other
  variables pass through as the session has them, terminal ones such as `TMUX` or `SSH_TTY`
  included, so don't let the script depend on them. It adds `ORCA_ROOT_PATH`,
  `ORCA_WORKTREE_PATH`, `ORCA_WORKSPACE_NAME`, their `CONDUCTOR_` copies and `GHOSTX_ROOT_PATH`,
  as Orca's runner sets them. No interactive shell runs, so `PATH` is the calling session's and
  may lack what that shell adds (Step 3, Process). It runs only `orca.yaml`'s script, not one set in Orca's repo settings, and
  in a start it stops setup after 240 s. Orca still copies the `.worktreeinclude` paths with
  setup skipped.
- **What it saves.** Each attempt (a run past its checks) writes `dv-setup/attempt-<n>.log` (the
  script's output and errors) and `dv-setup/result.json` (the latest attempt: `ok`, `exitCode`,
  `signal`, `timedOut`, times, paths and a `note` on what stopped it) in the worktree's own git directory
  (`git -C "<worktree>" rev-parse --absolute-git-dir`), which git doesn't track and removing the
  worktree deletes.
- **What it doesn't cover.** A worktree created in the Orca app or by `orca worktree create`
  without `--setup skip`, and a Director's 2a supervised start (`worker-start` creates the
  worktree and starts its agent in one command), still run setup in Orca's Setup tab. So turn off any
  shell-start prompt too (Gotchas), and keep the script working in both places.

## Step 4 — Test it through a real Orca worktree before merge

**Orca reads `scripts.setup` from the new worktree's own `orca.yaml`.** A worktree cut from the
default branch therefore has no script until the PR merges. Testing that way looks like
failure, but it isn't. Commit on the PR branch. If the main checkout has none of the files
`.worktreeinclude` names yet, put a throwaway one there (one the repo gitignores) **before**
the next command, so the test shows Orca's copy working. Then:

```bash
orca worktree create --repo id:<repoId> --name <topic>-setup-test --no-parent \
  --base-branch <pr-branch> --setup run --json
```

`--setup run` forces the script whatever the repo's policy. The PR branch needn't be pushed:
`--base-branch` takes a local branch that isn't on origin (Orca 1.4.257, 2026-11-17). **A repo with no `orca.yaml`**
(local files only, Step 3) has no script to force, read or lint: drop `--setup run`, poll for
the included files with the same timeout as below and name any that never arrive, check
`git -C "<worktreePath>" status --short` is clean (stop and report if it isn't), then delete the throwaway file and
remove the test worktree (Step 5).
Skip the terminal reading and linting below.

**A PR that changes `.worktreeinclude`, or the `.gitignore` rules for its paths, can't show
Orca's copy before merge.** Orca reads both from the main checkout (Step 3), so a worktree cut
from the PR branch is copied by the old rules. Test the rest before merge, and test the copy
after merge with a worktree cut from the default branch.

**A repo that opts in to plain-process setup (Step 3b)** is tested the way a Director's start
runs it. Create the test worktree with `--setup skip` in place of `--setup run`, so Orca runs no
setup, then run plain setup in it:

```bash
python3 -I "<this skill's base directory>/../director-mode/scripts/plain_setup.py" run --worktree "<worktreePath>" --timeout 240
```

`--timeout 240` gives setup the time a start gives it. The first line is the outcome:
`SETUP: ok`, `SETUP: ok (nothing to run: <why>)`, `SETUP: FAILED <why>` (the next lines name the files it saved and end with the
log's last lines) or `SETUP: NOT RUN <why>` (nothing ran and no log or result was written: an
`orca.yaml` outside Step 3b's shape, say). Judge it by the files it saved in the worktree's
git directory: `dv-setup/result.json` must have `ok` true (`exitCode`, `signal`, `timedOut` and
`note` say why not), `scriptSha256` not null and `note` null, and `dv-setup/attempt-<n>.log`
holds the script's output. `SETUP: ok (nothing to run: …)` fails the test: plain setup found no
setup script in the branch's `orca.yaml` (none, comments only, or an empty `setup` block), so
`scriptSha256` is null and `note` says why. Then check each gap from Step 1 is closed and
`git -C "<worktreePath>" status --short` is clean. Check the opt-in line on the PR branch; the
first line must start `PLAIN SETUP: on`:

```bash
python3 -I "<this skill's base directory>/../director-mode/scripts/plain_setup.py" gate --repo "<worktreePath>"
```

Delete the throwaway file and remove the worktree (Step 5). There is no Setup tab, so skip the
terminal reading below; lint as below.

Otherwise, with a script, the command returns before it finishes, so judge the run by what it leaves
behind: poll, with a timeout, for the artifacts Step 1 needs (the submodule checkout,
`.venv/bin/<tool>`, the included files). The script's output shows in one of the new
worktree's terminals, not always the first; in 1.4.257 it's the tab titled "Setup"
(`orca terminal list --worktree id:<repoId>::<worktreePath>`, then
`orca terminal read --terminal <handle>` on each). If the artifacts don't arrive, read them for
the error: under `set -e` a failed step, such as `git submodule update`, stops the script
there. Check each gap from Step 1 is closed and `git -C "<worktreePath>" status --short` is
clean, then delete the throwaway file and remove the worktree (Step 5).

With a script, lint the extracted script with `bash -n <extracted-script>` and
`shellcheck -s bash -S warning <extracted-script>`, since bash runs it (Step 3). For
failure cases, run it against a scratch `git worktree add` with both env vars set.

## Step 5 — Removing worktrees: Force, and no archive script

- **A submodule blocks a plain delete.** `git worktree remove` refuses a worktree with an
  initialized submodule, and Orca's plain delete doesn't pass `--force`. Orca then reports
  `removed: true, removing: true` while the worktree stays, stuck in "removing". Use
  `orca worktree rm --force`. It removes the directory (gitignored files and the submodule
  clone included), the git registration and Orca's entry. In 1.4.257 (2026-11-17) it keeps
  the local branch by default, `--force` included; `--delete-branch` attempts a safe delete,
  which keeps any branch Orca can't prove is merged. Older hosts keep their old policy.
- **Before Force, check the worktree being removed,** not the main checkout:
  `git -C "$W" status --porcelain --ignored --untracked-files=all`. Without
  `--untracked-files=all`, git collapses a directory into one `!! dir/` line.
- **Then check every initialized submodule.** Force deletes each submodule clone too, and a
  clean status, the parent's or the submodule's, doesn't show work that exists only in that
  clone. This lists, per submodule, its uncommitted changes, stash entries, and commits on
  local branches that no remote-tracking branch has:

  ```bash
  git -C "$W" submodule foreach --quiet --recursive \
    'echo "== $sm_path"; git status --porcelain; git stash list; git log --oneline --branches --not --remotes'
  ```

  Anything under a `==` line must be pushed or copied out first. Tags you created there aren't
  listed (`--tags` would also flag upstream release tags), so push those by hand. Remote-tracking
  refs can be stale, so an empty list is a strong hint, not proof.
- **Don't write a `scripts.archive` that deletes things.** dotfiles#225 tried one to clear
  the submodule automatically. Four review rounds each found a new way it could lose work: a
  staged gitlink, remote-tracking refs that outlive their branch, a tag-only pin, ref names,
  unreferenced objects. A script can't prove a clone is safe to delete. If one is ever needed
  for something harmless, Orca reads it from the **main checkout's** `orca.yaml`, and
  `orca worktree rm` skips it unless passed `--run-hooks`.

## Step 6 — Repo settings in Orca

- **Pin the base ref** when the main checkout may sit on a feature branch, so new worktrees
  start from the default branch and get the script:
  `orca repo set-base-ref --repo id:<repoId> --ref origin/main`.
- `setupRunPolicy: run-by-default` and `setupAgentStartupPolicy: start-immediately` are the
  defaults. An agent launched with the worktree starts while setup is still running, so keep
  setup fast or tell the agent to wait for it.

## Gotchas

- **`orca worktree rm` returns `ok: true` before removal finishes** (`removing: true`). Re-check
  `git worktree list` and `orca worktree list` before reporting a removal.
- **`orca worktree list` hides worktrees under `.claude/worktrees/`** (`wt new`,
  `claude --worktree`) when the repo's `externalWorktreeVisibility` is `hide`
  (`orca repo show --repo id:<repoId> --json`; 1.4.257, 2026-11-17). Use `git worktree list`
  to see every worktree.
- **A prompt at shell start can swallow the setup command, and setup then doesn't run.** Orca
  types its setup command, which starts with `bash`, into the Setup tab's interactive shell
  (Step 3, Process), and a prompt that reads a key as the shell starts takes the first character. On hal
  on 2026-12-05 UTC (the command was `bash -lc 'bash <…>/setup-runner.sh; …'`), oh-my-zsh's "Would
  you like to update? [Y/n]" took the `b`; zsh then ran `ash …` and printed
  `zsh: command not found: ash`, and the worktree had no `.venv`. The prompt shows only when an
  update is due, so the failure comes and goes. To see it, read the Setup tab's tail
  (`orca terminal read`, Step 4). Two fixes: turn the prompt off in the shell config (oh-my-zsh:
  `zstyle ':omz:update' mode reminder` in `~/.zshrc` before it sources `oh-my-zsh.sh`, which
  prints a reminder instead of asking), and plain-process setup (Step 3b), which types nothing
  into a shell. Plain setup covers only the Director's 2b starts, so keep the shell fix too.
- **Orca names branches `<user>/<name>`.** Rename with `git branch -m` if the repo has a
  convention (`feat/…`); Orca tracks the worktree by path.
- **Other top-level `orca.yaml` keys exist** (`setupAgentStartupPolicy`, `defaultTabs`,
  `issueCommand`, `environmentRecipes`, `worktree`). They're unverified here, so read Orca's
  settings-page template before using one.
