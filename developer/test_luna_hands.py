"""Offline unit tests for luna_hands parser, safety guard, runner, and desktop preview."""

import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import desktop
from luna_hands import (
    ActionGuard,
    ActionRunner,
    CanvasSnapshot,
    DryRunSink,
    MonotonicClock,
    ParsedAction,
    RejectedAction,
    ScreenBounds,
    create_sink,
    parse_script,
    quote_arg,
)


class LunaHandsParserTests(unittest.TestCase):
    def test_parse_valid_commands(self):
        script = 'move 10 20\nclick 100 150\ntype "Hello world"\nsay "Noted"\ndone "Complete"'
        actions = parse_script(script, width=800, height=600)
        self.assertEqual(len(actions), 5)
        self.assertTrue(all(isinstance(a, ParsedAction) for a in actions))
        self.assertEqual(actions[0].verb, "move")
        self.assertEqual(actions[0].params, {"x": 10, "y": 20})
        self.assertEqual(actions[1].params, {"x": 100, "y": 150, "button": "left", "count": 1})
        self.assertEqual(actions[2].params["text"], "Hello world")
        self.assertEqual(actions[4].params["text"], "Complete")

    def test_parse_rejects_out_of_bounds_and_unknown_verbs(self):
        actions = parse_script("click 900 100\nmove -1 5\nshell whoami\ntype \"unterminated", width=800, height=600)
        self.assertEqual(len(actions), 4)
        self.assertTrue(all(isinstance(a, RejectedAction) for a in actions))

    def test_quote_arg_escapes_and_rejects_control_chars(self):
        quoted = quote_arg('Say "hi" \\ now')
        parsed = parse_script("type " + quoted)[0]
        self.assertIsInstance(parsed, ParsedAction)
        self.assertEqual(parsed.params["text"], 'Say "hi" \\ now')
        with self.assertRaises(ValueError):
            quote_arg("line1\nline2")


class LunaHandsGuardAndRunnerTests(unittest.TestCase):
    def test_guard_blocks_press_right_click_unfocused_and_secrets(self):
        guard = ActionGuard(live=False, platform="windows")
        snap = CanvasSnapshot(b"", 800, 600, 0.0, ScreenBounds(0, 0, 800, 600, 1.0))

        async def run():
            press_act = parse_script("press ctrl+enter")[0]
            self.assertFalse((await guard.evaluate(press_act, snap)).allowed)

            rclick = parse_script("click 100 150 right 1")[0]
            self.assertFalse((await guard.evaluate(rclick, snap)).allowed)

            dclick = parse_script("click 100 150 left 2")[0]
            self.assertFalse((await guard.evaluate(dclick, snap)).allowed)

            type_act = parse_script('type "hello"')[0]
            # Unfocused target must be blocked
            self.assertFalse((await guard.evaluate(type_act, snap)).allowed)
            # Focused text area allowed
            ok = await guard.evaluate(
                type_act,
                snap,
                target_desc='text area "Synthetic editor"',
                target_elements=[{"role": "AXTextArea", "title": "Synthetic editor"}],
            )
            self.assertTrue(ok.allowed)

            # Secret text must be blocked even when focused
            secret_act = parse_script('type "api_key=sk-1234567890abcdef"')[0]
            blocked_secret = await guard.evaluate(
                secret_act,
                snap,
                target_desc='text area "Synthetic editor"',
                target_elements=[{"role": "AXTextArea", "title": "Synthetic editor"}],
            )
            self.assertFalse(blocked_secret.allowed)

        asyncio.run(run())

    def test_live_guard_blocks_non_type_and_create_sink_refuses_global_live(self):
        with self.assertRaises(PermissionError):
            create_sink(live=True)

        live_guard = ActionGuard(live=True, platform="windows")
        click_act = parse_script("click 100 150")[0]
        decision = asyncio.run(live_guard.evaluate(click_act))
        self.assertFalse(decision.allowed)

    def test_dry_run_runner_never_injects(self):
        sink = create_sink(live=False)
        self.assertIsInstance(sink, DryRunSink)
        runner = ActionRunner(sink, MonotonicClock(), live=False)
        act = parse_script("click 100 150")[0]
        outcome = asyncio.run(runner.run_step(act))
        self.assertFalse(outcome.injected)
        self.assertIsNone(outcome.error)
        self.assertEqual(len(outcome.events), 3)
        self.assertEqual(len(sink.recorded), 3)


class DesktopPreviewIntegrationTests(unittest.TestCase):
    def test_preview_simulates_valid_script(self):
        res = desktop.run_preview('click 100 150\ntype "Luna sandbox"\ndone "ready"')
        self.assertEqual(res["mode"], "Luna Hands dry-run")
        self.assertEqual(res["draft"], "Luna sandbox")
        self.assertFalse(res["injected"])
        self.assertGreater(res["events"], 0)
        self.assertTrue(all(r["status"] == "simulated" for r in res["rows"]))

    def test_preview_blocks_key_chords_and_unfocused_typing(self):
        res = desktop.run_preview('press ctrl+enter\ntype "no focus"')
        self.assertTrue(all(r["status"] == "blocked" for r in res["rows"]))
        self.assertEqual(res["events"], 0)
        self.assertFalse(res["injected"])

    def test_plan_generates_and_simulates_draft(self):
        res = desktop.plan("Type HELLO42", lambda prompt, sys_prompt: '{"draft":"HELLO42"}')
        self.assertEqual(res["preview"]["draft"], "HELLO42")
        self.assertFalse(res["preview"]["injected"])


if __name__ == "__main__":
    unittest.main()
