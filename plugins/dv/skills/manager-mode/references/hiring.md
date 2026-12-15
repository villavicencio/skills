## Hiring an engineer

Write the brief first; the hire follows from what it asks for, not from habit. When the
`orcacompass` skill is installed, load it before the first hire; this section uses its scales
and route results. Change no OrcaCompass or Orca setting (`setup`, `prefer`, `ban`, `unban`,
`agents enable`, `disable`, `only` or `reset`, `rejected --clear`): if OrcaCompass offers its
first-time setup, route on its defaults without running it, and say so in your report to me.

### Rating the needs and the effort demand

**Needs.** Rate the brief on three axes, coding, agentic and reasoning, each `min`, `low`,
`mid`, `high` or `top` (the `orcacompass` skill, "Rate the three needs", defines them; use `top`
only where it allows):

| The brief is | Needs |
|---|---|
| Mechanical: fully spelled out, with no judgment left in it, and one command shows whether it was done (a search or inventory, running a suite and reporting the result, an edit whose exact text is in the brief) | `low` on all three |
| Engineering that a test or a check can prove (a fix for a named finding, a test file, a documented procedure, a merge of the default branch with ordinary conflicts) | `mid` on all three |
| Open in some way the brief cannot close (a design choice, a cause not yet known, reasoning across many files, code on a trust or security boundary, a review of another agent's work, a result that is hard to check from a report) | each axis rated from the work it contains |

**Effort demand** is chosen separately for each brief, from the work, never from the needs or
the model. Ask how much reasoning a correct result needs, and how hard a wrong one is to catch
with the checks the brief has:

| Demand | The work |
|---|---|
| `low` | The approach is known and the decisions are mechanical: a lookup, a run-and-report, an exact edit, a straightforward step of a written plan. |
| `moderate` | The approach is mostly clear, with local decisions or routine investigation: a change that follows an existing pattern, a bug the error points to, tests for known behaviour. |
| `high` | Finding or checking the right approach takes real investigation, non-obvious deductions or resolving competing constraints: a cause not yet found, a plan with real trade-offs, an invariant that is hard to keep or check. |
| `exceptional` | Rare. It needs unusually deep reasoning across competing explanations; say why in the brief. |

OrcaCompass maps the demand to an effort the route supports (with no `effortPolicy` set, its
`balanced` map: `low` to `low`, `moderate` to `medium`, `high` to `high`, `exceptional` to
`xhigh`), taking the next higher effort a model offers and never a lower one. No demand maps
to `max`; `max` comes only as an owner's exact effort.

**Owner constraints.** An agent, model or effort that I named for this hire, or that a dv skill
or this project's instructions set for this kind of hire, is kept as given, and the brief cites
its source, on every path. On a route call an agent replaces your own harness's `--agent` with
`--agent <id>`, a model goes as `--use <agent>/<model>`, and an effort as `--effort <level>` in
place of `--demand`; a native hire uses that agent's tool and that model, or holds if it can't.
When an owner-named agent can't launch natively and the hire holds, release the `ok` route's
reservation with `orcacompass release --reservation <reservation.id> --outcome failed-before-launch`.
An owner's exact effort is never raised or lowered: when no route
can apply it, the hire waits until that owner chooses another effort explicitly.

### Routing through OrcaCompass

This is the path for every Claude or Codex hire. OrcaCompass chooses the model and effort and
reserves the quota; you launch the engineer on the native path ("Native hires"):

1. **Route**, one call per engineer:
   `orcacompass route --need coding=<l>,agentic=<l>,reasoning=<l> --demand <d> --agent <your harness> --tier-reason "<one line>" --json`,
   where `<your harness>` is `claude` under Claude Code and `codex` under Codex, since the
   native launch starts only your own harness's models; apply any owner constraint as above.
   Read `status`, `reasons`, `warnings` and `effort`; exit 0
   alone does not mean a route exists. Put `downgraded`, `coverageNote` and a caution warning in
   the brief, as the `orcacompass` skill says ("Handle the result").
2. **On `ok`**, write down `reservation.id` and the route's `route` and `effort`, then launch
   the engineer at once on the native path with the route's model and effort and the startup
   check below as its first task, never the production brief. No Orca dispatch attaches to
   this reservation, so `orcacompass verify` does not apply; OrcaCompass treats a reservation
   nobody confirms within `reservations.pendingMinutes` (default 10) as abandoned and still
   counts it until a fresh usage snapshot covers it. End it yourself, by its id:
   `orcacompass release --reservation <reservation.id>` when the unit ends (its final report
   checked); add `--outcome cancelled` for an engineer you stopped after it started, and
   `--outcome failed-before-launch` only when no engineer started on it (you decided not to
   launch, or the launch failed). `failed-before-launch` stops counting the quota at once, so
   it never goes on a reservation whose engineer started, even one you stopped.
3. **On no eligible route**: `decide`, `none`, or a refused reservation (exit 1 with
   `quota could not be reserved` on stderr, nothing routed). Launch nothing. Write the
   `reasons` and `options` it returned, or the error, in your written state and send it as a
   question ("Questions go to the Director first"), with your recommendation. Offer
   only the entries `decide` returned: WAIT when `options.wait` is set, each `options.use` entry, each
   `options.lower` entry with its `shortfall` and `use` flag; after `none` or a refused
   reservation, offer WAIT (route again later). The way forward meanwhile is to
   wait: no hire for that unit, while work that doesn't depend on it goes on; with no answer
   that counts, the hire holds. On an answer that
   counts, route again as the chosen option says. An option that changes or drops an owner's
   exact effort (a `lower` entry with `effort: null` drops it) needs that owner's own explicit
   choice (mine, for an effort a rule sets), never a Director's or Head's answer; so does another
   effort the `reasons` name, or routing without `--effort`, which you route again for before
   offering any route it gives.
4. **On a mistake in your call**, fix it and route again: exit 1 whose stderr gives a message
   followed by the usage text (an unknown flag, value, effort or demand, a missing `--need` or
   `--tier-reason`, a malformed `--use`), or a warning that names an unknown agent id. When
   that warning comes on an `ok` route, first release its unused reservation with
   `orcacompass release --reservation <reservation.id> --outcome failed-before-launch`.
5. **Only when OrcaCompass itself fails**, outside its routing answer (`orcacompass` is
   missing; exit 2, `config error:`, which you report and do not fix; or exit 1 with any other
   `error:`, such as a crash), hire on the native path below by its own model rule, when its
   startup check can verify the authorized settings; otherwise hold the hire. Write why in your
   written state and in the brief.

### Native hires

On an `ok` route, the engineer gets the route's model and effort. The model rules below choose
the model only when OrcaCompass itself fails (step 5 above).

- **Claude Code:** the Agent tool with `model` and `effort`. On a route, `model` is the Agent
  tool's value for the route model's family (`sonnet` for `claude-sonnet-5-5`), and the startup
  check shows whether it reached the route's model. Without a route, unless an owner set it, the model follows the needs: every
  axis `low` or below, `haiku`; every axis `mid` or below, `sonnet`; any axis `high` or `top`,
  `opus`. The effort is the route's, or without one the demand's in the `balanced` map above, or the owner's exact effort.
- **On either native path, an effort the model lacks is never replaced by a lower one.** For a
  demand, take the next higher level the model offers and say so in the brief, or, with none,
  a stronger model that has it, or, with none, send it as a question as for `decide`. An owner's
  exact effort the model lacks takes that owner's explicit choice or a hold.
- **Under Codex** (your agent tool is `spawn_agent`), the same rule by role: the Haiku role is
  Codex's fast, affordable model, the Sonnet role its balanced coding model, the Opus role its
  most capable model.
  - **The model list.** Before the first native hire, list the models with `codex debug models | jq -r '.models[] | select(.visibility=="list") | [.slug, .description, ([.supported_reasoning_levels[].effort] | join(","))] | @tsv'`. If the command fails or prints no models, report that the model list could not be read and hire no one natively until it can. The raw catalog is huge (about 165,000 tokens), so never read it unfiltered. For the Haiku and Sonnet roles, pick the slug whose `description` fits the role best. For the Opus role, take the first line of that output: Codex lists its default model first. Do not match the Opus role by description, because a description says what a model is good at, not how it ranks: in a live run the newest model read "efficient" and a match picked a previous-generation model. Name the slug and a one-line reason in each brief. Keep no table of slugs here: the list changes with each Codex release, so read it fresh.
  - **Effort.** `reasoning_effort` takes the route's effort, or without a route the demand's effort, or the owner's exact effort. A model offers the levels in its `supported_reasoning_levels`; one it lacks takes the rule above.
  - **Names.** Wherever this skill says the Agent tool, `model` or `effort`, read `spawn_agent`, `model` or `reasoning_effort`, and `ListAgents` as `list_agents`, which lists only this session's agents. Other sessions are in the interactive `codex agents` browser, which you cannot drive. So the ticket check's lookup of running agents and sessions covers only this session's agents under Codex: say so, and by its own rule the verdict cannot be `ready`; it is `ready with caveats` or `blocked`. The brief's "Needs, effort and route" line carries the slug and the `reasoning_effort`.
  - **Every native Codex hire passes `model` and `reasoning_effort` with `fork_turns` set to `"none"`.** A full-history fork (`fork_turns` omitted or `"all"`) inherits the parent's model and effort and ignores both settings, so it would run on yours.

### OpenCode hires

Only when I name OpenCode for a hire, and not yet: there is no OpenCode launch whose startup
evidence is tied to that engineer until VIL-1528 adds one, so an OpenCode hire holds; say so to
me and offer a Claude or Codex route. Its model choice is a role mapping of its own, kept apart
from OrcaCompass's quota routing:

- **Default and alternate.** On the host, account and project the engineer will run in, list
  the live catalog with `opencode models`. From it, pick a default and an alternate whose models
  meet the hire's needs (`orcacompass ranking` shows each model's profile), when both are
  eligible. A model or variant on that list is not yet proof that it can be reached or set.
- **Effort.** OpenCode takes effort as a model variant (`provider/model#variant`), and each
  model has its own; no command lists them, so a variant is proven only by launch evidence
  that shows it.
- **Use OpenCode as installed.** Change no host configuration: no `opencode auth`, `plugin`,
  `mcp` or config change, and no upgrade.

### The startup check

Every engineer you hire starts with this check, and the production brief goes only to an
engineer that passed it:

1. **The first task is the check only:** `Startup check: change nothing and read nothing in the
   repository. Reply in one line with your harness, model and effort, then finish.`
2. **Collect runtime evidence** of what runs, independent of what was requested: the
   provider's own record of that engineer's turns, found by the id its launch returned. For
   Claude Code it is the transcript
   `~/.claude/projects/<project folder>/<top-level session id>/subagents/agent-<the agent id the Agent tool returned>.jsonl`
   (the top-level chat's id even when a sub-agent hired it), its assistant entries'
   `message.model` and `effort`. For Codex it is the rollout under `~/.codex/sessions/` whose
   `session_meta` names your own thread as `parent_thread_id` and, as
   `source.subagent.thread_spawn.agent_path`, the `task_name` that `spawn_agent` returned
   (`session_meta`'s `model_provider`, `turn_context`'s `model` and `effort`). Exactly one
   rollout must match both; when you cannot read your own thread id, or none or more than one
   matches, there is no verified evidence. The route output, `launchArgs`, a sidecar
   `.meta.json` and the engineer's own reply show what was asked or claimed, so they are not
   runtime evidence (in the live checks every engineer misreported its effort or could not
   state it).
3. **Record** in your written state: the route reason (the `--tier-reason` and the route's
   `reasons`, or why OrcaCompass failed), the requested and the actual harness, provider, model and
   effort, whether the effort is set by flag, model variant or provider default (a route's
   `effort.applied`: `flag`, `model-id` or `provider-default`), and where the evidence is (file
   and line, or command and output).
4. **Bound it.** The evidence must be in hand within 10 minutes of the start, with a background
   timer as "Wait up to 10 minutes" under "Questions go to the Director first" says; otherwise
   it counts as not verified.
5. **On a match, once the startup task has finished** (the engineer returned), send the
   production brief to that same engineer: a Claude engineer by SendMessage to its agent id, a
   Codex one with Codex's
   follow-up tool for a spawned agent (`followup_task` or `send_input`, by Codex version). A match
   means the actual harness, provider and model are the authorized ones, and the actual effort
   is the authorized one: an owner's exact effort exactly, otherwise the effort the route or
   the native rule resolved. With `provider-default`, only evidence that shows that effort
   matches. The evidence holds for that engineer only; another engineer takes its own check.
6. **On a mismatch, or no verified evidence**, hold the production brief. Stop the engineer if
   it is still running, with the harness's own stop; end its reservation, if it has one, with
   `--outcome cancelled` (step 2 of "Routing through OrcaCompass"); and record what differed.
   When only the launch arguments were wrong, retry the same route (on OrcaCompass,
   `--use <agent>/<model>` for it) with the authorized arguments; when the route itself can't
   give the authorized settings, the evidence applies to this job class (the same needs, demand
   or exact effort, and launch path): hire again without that route for this job class only
   (another model, through another option's `use` flag or `--use <agent>/<model>` on
   OrcaCompass, or, only when OrcaCompass itself fails (step 5 of "Routing through OrcaCompass"), by the native rule), and write the reason and that scope in your written state. Never turn it into a ban
   or a settings change. With no other route, take the `decide` path above, or hold.

### Rules that go with hiring

- **Every hire names its needs, its effort demand or an owner's exact effort, and its route, with
  a one-line reason. This is a rule, not advice.** Set the model and the effort on every launch;
  an agent started without a model may run on the session's own model.
- **The session's own model is not a choice.** Do not let an agent inherit the session's model
  unless I ask. A route that lands on the model the session runs on is fine; what counts is that
  you rated the hire and verified the route. A fork (`subagent_type: "fork"`) always runs on the
  session's model, so do not fork engineering work.
- **Anything that starts agents is a hire.** A skill whose procedure spawns agents, a workflow script, or a worker in another tool counts. An engineer may run such a procedure only when the procedure names each agent's model and effort, and it records each agent's actual model and effort from that agent's own transcript before relying on its output; an agent whose transcript does not show its named model and effort is not relied on. Record each such agent in the written state, with what it runs on.
- **When two ratings fit, take the lower one** and rely on the evidence check. This holds for
  each need and for the demand.
- **Escalate on a failed check, one setting at a time.** If a report fails your evidence check,
  raise one setting and put the failure in the brief. Raise the demand one level when the
  engineer understood the task and missed cases; raise the need on the axis it fell short on
  when it misread the task or could not do it. Do not retry unchanged.
- **A reviewer's needs are never below its author's** on any axis.
- **Sub-agents:** an engineer may spawn sub-agents with needs at or below its own for parts of
  its unit, each with a named model and effort like any hire, and stays responsible for what
  they produce. Say so in every brief. A background sub-agent's report can reach the session
  above the engineer instead of the engineer, so engineers should prefer foreground sub-agents,
  and you pass on any such report that reaches you. Warn engineers that resuming a sub-agent
  by message (`SendMessage`) can run it in the background, as it did on Skills PR 156.
  For a check the engineer must wait for, use a fresh foreground sub-agent.
- **Record each hire** in the written state of who is doing what: its needs, demand or exact
  effort, route, reservation id, and its startup evidence, so I can see what was spent where.

If you cannot rate a unit's needs and demand with a reason, the brief is not finished: split the
unit until you can.
