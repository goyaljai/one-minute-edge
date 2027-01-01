"""Background choices persist without changing legacy jobs or reusing a stale palette."""
import unittest

from appearance import DEFAULT, choices, ensure_palette, from_form
from editor import submit
from jobs import read, write
from test_phase1 import Workspace


class BackgroundChoices(Workspace, unittest.TestCase):
    def form(self, nonce, *, scenery=None, animation=None):
        data = dict(title="Why does a request retry?", brief="Show one request and its retry.",
                    prompt="", language="english", format="B", intent="create",
                    appearancePresent="1", nonce=nonce)
        if scenery:
            data["showScenery"] = "on"
        if animation:
            data["showAnimation"] = "on"
        return data

    def test_four_choices_and_legacy_default(self):
        for i, (scenery, animation) in enumerate(((True, True), (True, False),
                                                   (False, True), (False, False)), 1):
            job = submit(self.settings, self.form(f"{i:032x}", scenery=scenery,
                                                  animation=animation))
            self.assertEqual(choices(read(job / "request.json")),
                             {"scenery": scenery, "animation": animation})
        old = submit(self.settings, dict(title="Earlier job", intent="save", nonce="f" * 32))
        self.assertEqual(choices(read(old / "request.json")), DEFAULT)
        self.assertNotIn("appearance", read(old / "request.json"))
        with self.assertRaisesRegex(ValueError, "Invalid background"):
            from_form({"appearancePresent": "1", "showScenery": "yes"})

    def test_same_topic_reuses_palette_and_changed_topic_gets_a_new_one(self):
        first = submit(self.settings, self.form("a" * 32, animation=True))
        second = submit(self.settings, self.form("b" * 32, scenery=True, animation=True))
        calls = []
        def invoke(config, role, prompt, schema, check):
            calls.append((role, prompt))
            return check({"problem": "#33121d", "explain": "#102439", "reveal": "#30220d"})
        first_colors = ensure_palette(first, self.settings, invoke)
        self.assertEqual(ensure_palette(second, self.settings, invoke), first_colors)
        self.assertEqual(len(calls), 1)
        self.assertEqual(read(first / "palette.json")["colors"], first_colors)
        request = read(second / "request.json")
        request["title"] = "Why does another request fail?"
        write(second / "request.json", request)
        ensure_palette(second, self.settings, invoke)
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
