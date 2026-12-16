"""Static checks of skill instructions for the cases in cleanup-batch.md."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import threading
import unittest
import urllib.error
import urllib.request
from urllib.parse import urljoin


ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "plugins/dv/skills"
FIXTURES = ROOT / "tooling/evals/cleanup-batch.md"


def read(path):
    return " ".join((SKILLS / path).read_text().split())


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def headingless_examples(fixture_text):
    section = fixture_text.split("## Headingless proposals", 1)[1]
    pattern = re.compile(
        r"^Input \((?P<kind>[^)]+)\) — “(?P<input>[^”]+)”\s*\n\s*```markdown\n"
        r"(?P<draft>.*?)\n```",
        re.M | re.S,
    )
    return [(m.group("kind"), m.group("input"), m.group("draft"))
            for m in pattern.finditer(section)]


def done_lines(draft):
    after = draft.split("## Done means", 1)[1]
    return [line[len("- [ ] "):] for line in after.splitlines() if line.startswith("- [ ] ")]


def draft_errors(input_text, draft, scope_expected):
    errors = []
    flat = " ".join(draft.split())
    for sentence in sentences(input_text):
        if sentence not in flat:
            errors.append(f"omits original sentence: {sentence}")
    has_scope = bool(re.search(r"^## Scope\s*$", draft, re.M))
    if has_scope != scope_expected:
        errors.append("Scope must appear only in the multi-step draft")
    lines = [line.lower() for line in done_lines(draft)]
    help_lines = [line for line in lines if "help link" in line]
    old_lines = [line for line in lines if "old url" in line]
    if len(help_lines) != 1 or "help link opens the current guide" not in help_lines[0]:
        errors.append("Done means must check the updated help link separately")
    if scope_expected:
        if len(old_lines) != 1 or "old url redirects to the current guide" not in old_lines[0]:
            errors.append("Done means must require the old URL to redirect to the current guide")
        elif old_lines[0] == help_lines[0] or "help link" in old_lines[0]:
            errors.append("the old URL redirect check must be separate from the help link check")
    elif old_lines:
        errors.append("the one-step draft has no old URL to redirect")
    return errors


def headingless_example_errors(fixture_text):
    errors = []
    examples = headingless_examples(fixture_text)
    if len(examples) != 2:
        return [f"expected two headingless examples, found {len(examples)}"]
    for (kind, input_text, draft), scope_expected in zip(examples, (False, True)):
        for error in draft_errors(input_text, draft, scope_expected):
            errors.append(f"{kind}: {error}")
    return errors


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_no_redirect(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(urllib.request.Request(url), timeout=5) as response:
            return response.status, response.headers.get("Location"), response.read().decode()
    except urllib.error.HTTPError as error:
        try:
            return error.code, error.headers.get("Location"), error.read().decode()
        finally:
            error.close()


def accepts_moved_guide(help_url, old_url, guide, fetch):
    status, _, body = fetch(help_url)
    if status != 200 or body != guide:
        return False
    status, location, _ = fetch(old_url)
    if status not in (301, 302, 303, 307, 308) or not location:
        return False
    if urljoin(old_url, location) != help_url:
        return False
    status, _, body = fetch(help_url)
    return status == 200 and body == guide


class CleanupBatch(unittest.TestCase):
    def test_covered_losses_and_suggestions_need_a_current_reply(self):
        note = read("closeout/references/parent-note.md")
        self.assertIn("Worktree and Standing yes for lines", note)
        self.assertIn("independent future suggestions in NOTICED, NOT FILED", note)
        rule = read("manager-mode/references/supervised-session.md")
        repair = rule.split("If a note puts covered losses", 1)[1].split(
            "If the work ends any other way", 1)[0]
        self.assertLess(repair.index("Run `dv:closeout` again"),
                        repair.index("wait for a fresh reply to that copy"))
        for hold in ("pending decision", "unreadable decision record", "uncovered loss"):
            self.assertIn(hold, repair)

    def test_director_cannot_fall_back_on_a_stale_note(self):
        director = read("director-mode/SKILL.md")
        self.assertIn("separate suggestions under `WAITING ON` fail this check", director)
        self.assertIn("before any ordinary fallback", director)
        self.assertIn("full `Saved at:` path (including any collision suffix)", director)
        self.assertIn("same session’s idle notice after that reply", director)
        for result in ("refused: …", "not released (retained)"):
            action = director.split(f"**`RESULT: {result}`", 1)[1].split("- **", 1)[0]
            self.assertLess(action.index("supervised note check passes again"),
                            action.index("check 4"))

    def test_first_remote_read_unavailable(self):
        director = read("director-mode/SKILL.md")
        self.assertIn("record `OWED PR discovery` as specified below before any further remote read", director)
        self.assertIn("write and verify an `OWED PR discovery` line", director)
        self.assertIn("At every seam and at startup after copying forward owed lines, "
                      "resume each pending `OWED PR discovery`", director)
        self.assertIn("Keep discovery open through any incomplete read, unavailable attachment", director)

    def test_state_drift_on_normal_and_recovered_removal(self):
        rule = read("director-mode/SKILL.md").split("**Clear a PR prerequisite.**", 1)[1]
        normal, recovery = rule.split("5. After interruption", 1)
        self.assertLess(normal.index("W’s exact status name and status type"),
                        normal.index("removeBlockedBy"))
        self.assertIn("W’s status name and type equal to the snapshot", normal)
        self.assertIn("even with an absent edge, compare against the original snapshot, "
                      "including W’s status name and type", recovery)
        self.assertIn("final read-back matching W’s original status name and type", recovery)

    def test_headingless_fallback(self):
        rule = read("groom/references/edit.md").split("**Headingless text", 1)[1].split(
            "**Whole-description replacement", 1)[0]
        self.assertIn("applicable nonempty sections", rule)
        self.assertIn("always include Why and Done means", rule)
        self.assertIn("Omit Scope for one step and include Scope for multiple steps", rule)
        self.assertIn("Only an explicit yes", rule)

    def test_headingless_examples_keep_requests_and_prove_redirect(self):
        fixture = FIXTURES.read_text()
        self.assertEqual([], headingless_example_errors(fixture))
        one_step, two_step = headingless_examples(fixture)
        for kind, input_text, draft in (one_step, two_step):
            self.assertEqual(len(sentences(input_text)), 2, kind)
        omitted_one_step = fixture.replace(
            "## Why\nThe help link is stale. Point it to the current guide.",
            "## Why\nThe help link is stale.",
        )
        self.assertNotEqual(omitted_one_step, fixture)
        self.assertTrue(any("omits original sentence" in e
                            for e in headingless_example_errors(omitted_one_step)))
        omitted_two_step = fixture.replace(
            "## Why\nThe guide moved. Update the help link and redirect the old URL.",
            "## Why\nThe guide moved.",
        )
        self.assertNotEqual(omitted_two_step, fixture)
        self.assertTrue(any("omits original sentence" in e
                            for e in headingless_example_errors(omitted_two_step)))
        regressed_redirect = fixture.replace(
            "- [ ] The old URL redirects to the current guide.",
            "- [ ] The old URL opens the current guide.",
        )
        self.assertTrue(any("redirect" in e
                            for e in headingless_example_errors(regressed_redirect)))
        combined_check = fixture.replace(
            "## Done means\n- [ ] The help link opens the current guide.\n"
            "- [ ] The old URL redirects to the current guide.\n```\n",
            "## Done means\n- [ ] The help link and the old URL both open the current guide.\n```\n",
        )
        self.assertNotEqual(combined_check, fixture)
        self.assertTrue(headingless_example_errors(combined_check))
        scope_in_one_step = fixture.replace(
            "## Why\nThe help link is stale. Point it to the current guide.\n\n## Done means",
            "## Why\nThe help link is stale. Point it to the current guide.\n\n"
            "## Scope\n1. Point it to the current guide.\n\n## Done means",
        )
        self.assertTrue(any("Scope" in e
                            for e in headingless_example_errors(scope_in_one_step)))

    def test_old_url_serving_same_guide_without_redirect_fails(self):
        guide = "current guide\n"
        routes = {
            "/guide": (200, None, guide),
            "/old-same": (200, None, guide),
            "/old-redirect": (301, "/guide", ""),
        }

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status, location, body = routes.get(self.path, (404, None, "missing"))
                self.send_response(status)
                if location:
                    self.send_header("Location", location)
                self.send_header("Content-Length", str(len(body.encode())))
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_address[1]}"
            self.assertTrue(accepts_moved_guide(
                base + "/guide", base + "/old-redirect", guide, fetch_no_redirect))
            self.assertFalse(accepts_moved_guide(
                base + "/guide", base + "/old-same", guide, fetch_no_redirect))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
