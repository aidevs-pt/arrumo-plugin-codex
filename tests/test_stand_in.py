"""The stand-in in `tests/stand-in` must take what manifest.json gives the real program and answer
where manifest.json tells Arrumo to look. These tests build the command from the manifest, so a
change to the manifest fails here until the stand-in follows it."""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["agentProvider"]["cli"]
STAND_IN = ROOT / "tests" / "stand-in" / CLI["executable"]


def run(args, prompt=""):
    environment = {**os.environ, "ARRUMO_STAND_IN_ANSWERS": str(ROOT / "tests" / "answers")}
    return subprocess.run([str(STAND_IN), *args], input=prompt, capture_output=True, text=True, env=environment, check=False)


def filled(args, values):
    """The manifest's arguments with their placeholders filled; unset ones are left out, as Arrumo does."""
    return [values.get(arg, arg) for arg in args if not (arg.startswith("{") and arg not in values)]


class StandIn(unittest.TestCase):
    def test_it_reports_a_sign_in(self):
        self.assertEqual(run(CLI["authStatusArgs"]).returncode, 0)

    def test_a_question_is_answered_where_the_manifest_reads_the_answer(self):
        structured = CLI["structuredRun"]
        self.assertEqual(structured["result"], {"source": "outputFile"})
        with tempfile.TemporaryDirectory() as folder:
            schema, output = Path(folder, "schema.json"), Path(folder, "answer.json")
            schema.write_text(json.dumps({"title": "the script", "type": "object"}), encoding="utf-8")
            values = {"{schemaPath}": str(schema), "{outputPath}": str(output), "{ephemeral}": structured["ephemeralArgs"][0]}
            done = run(filled(structured["args"], values), "Write the script.")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), {"asked": "the script", "prompt": "Write the script."})
            session = structured["resume"]["session"]
            self.assertEqual(session["stream"], "stderr")
            self.assertTrue(any(re.match(session["pattern"], line) for line in done.stderr.splitlines()), done.stderr)

    def test_what_it_was_not_made_for_is_refused(self):
        done = run(["exec", "--unknown"])
        self.assertNotEqual(done.returncode, 0)


if __name__ == "__main__":
    unittest.main()
