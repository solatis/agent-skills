"""Tests that each step-script skill runs from a lone copy of its directory.

Each skill is copied to a temporary folder and walked by the commands that its
SKILL.md and its steps print. Every command runs with `python3 -I`, so an
import from outside the script's own file or the standard library fails.

    python3 -m unittest discover -s tests
"""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
NAMES = ("codebase-analysis", "deepthink", "problem-analysis", "prompt-engineer")

# The longest walk, deepthink in full mode, has 18 steps.
MAX_STEPS = 25


def fill(cmd, answers):
    """Replace each slot of a printed command, as the reader of the step does."""
    for slot, answer in answers.items():
        cmd = re.sub(slot, answer, cmd)
    return cmd


def first_command(skill):
    """Return the working directory, or None, and the first command of SKILL.md."""
    text = (skill / "SKILL.md").read_text().replace("<skill-dir>", str(skill))
    tag = re.search(r'<invoke working-dir="(.*?)" cmd="(.*?)" />', text)
    if tag:
        return tag.group(1), tag.group(2)
    return None, re.search(r"^```bash\n(.*)\n```$", text, re.M).group(1)


def next_command(output, mode):
    """Return the working directory and command of the next step, or None."""
    m = re.search(r"^NEXT STEP:\n(?: +Working directory: (.*)\n)? +Command: ((?:.|\n)*?)\n\n",
                  output, re.M)
    if not m:
        return None
    # deepthink's step 5 prints one command per mode.
    branch = re.search(rf"^If {mode}: (.*)$", m.group(2), re.M)
    return m.group(1), branch.group(1) if branch else m.group(2)


def subagent_command(output):
    """Return the working directory and command that a step gives its subagents."""
    found = set(re.findall(r"^(?:Working directory: (.*)\n)?Command: (.*)$", output, re.M))
    assert len(found) == 1, found
    cwd, cmd = found.pop()
    return cwd or None, cmd


class LoneCopyTest(unittest.TestCase):
    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="lone skill ")).resolve()
        self.addCleanup(shutil.rmtree, root)
        self.elsewhere = root / "elsewhere"
        self.elsewhere.mkdir()
        self.root = root

    def copy(self, name):
        return Path(shutil.copytree(SKILLS / name, self.root / name))

    def run_command(self, cwd, cmd):
        isolated = re.sub(r"^python3 ", "python3 -I ", cmd)
        self.assertNotEqual(isolated, cmd)
        done = subprocess.run(isolated, shell=True, cwd=cwd or self.elsewhere,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, f"{cmd}: {done.stderr}")
        return done.stdout

    def walk(self, start, answers=None, mode="FULL"):
        """Follow the printed commands from start and return each step's output."""
        outputs = []
        while start and len(outputs) < MAX_STEPS:
            cwd, cmd = start
            outputs.append(self.run_command(cwd, fill(cmd, answers or {})))
            start = next_command(outputs[-1], mode)
        self.assertIn("WORKFLOW COMPLETE", outputs[-1])
        return outputs

    def titles(self, outputs):
        return [o.splitlines()[0].split(" - ", 1)[1] for o in outputs]

    def test_deepthink(self):
        start = first_command(self.copy("deepthink"))
        for mode, confidence, count in (("FULL", "certain", 14), ("FULL", "low", 18),
                                        ("QUICK", "certain", 8), ("QUICK", "low", 12)):
            with self.subTest(mode=mode, confidence=confidence):
                steps = self.walk(start, {"<your_confidence>": confidence}, mode)
                self.assertEqual(len(steps), count, self.titles(steps))
                if mode == "FULL":
                    dispatch = next(s for s in steps if s.startswith("DEEPTHINK - Dispatch"))
                    self.assertEqual(len(self.walk(subagent_command(dispatch))), 8)

    def test_problem_analysis(self):
        start = first_command(self.copy("problem-analysis"))
        for confidence, count in (("high", 6), ("certain", 6), ("low", 9)):
            with self.subTest(confidence=confidence):
                steps = self.walk(start, {r"\{exploring\|.*?\}": confidence})
                self.assertEqual(len(steps), count, self.titles(steps))

    def test_codebase_analysis(self):
        start = first_command(self.copy("codebase-analysis"))
        for confidence, count in (("certain", 5), ("low", 7)):
            with self.subTest(confidence=confidence):
                steps = self.walk(start, {r"\{exploring\|.*?\}": confidence})
                self.assertEqual(len(steps), count, self.titles(steps))
                self.assertEqual(self.titles(self.walk(subagent_command(steps[1]))),
                                 ["Orient", "Map", "Extract", "Report"])

    def test_prompt_engineer(self):
        skill = self.copy("prompt-engineer")
        start = first_command(skill)
        for scope, count in (("single-prompt", 7), ("ecosystem", 8),
                             ("greenfield", 7), ("problem", 7)):
            with self.subTest(scope=scope):
                answers = {r"<(determined-)?scope>": scope,
                           "<SELECTED_CATEGORIES>": "efficiency,context/reframing"}
                steps = self.walk(start, answers)
                self.assertEqual(len(steps), count, self.titles(steps))
                named = {p for s in steps for p in re.findall(r"(?:: |-> )(/.*?\.md)", s)}
                self.assertTrue(named)
                for path in named:
                    self.assertTrue(Path(path).is_relative_to(skill) and Path(path).is_file(), path)


class TextTest(unittest.TestCase):
    def test_no_script_or_skill_text_names_another_source_or_skill(self):
        others = {p.name for p in SKILLS.iterdir()} | {"decision-critic", "AskUserQuestion"}
        for name in NAMES:
            files = [SKILLS / name / "SKILL.md", *(SKILLS / name / "scripts").glob("*.py")]
            for path in files:
                text = path.read_text()
                for word in ("{{", "skills.lib", "kt-", "role_models", "/Users/"):
                    self.assertNotIn(word, text, path)
                for other in others - {name}:
                    self.assertNotRegex(text, rf"(?<![\w-]){other}(?![\w-])", path)


if __name__ == "__main__":
    unittest.main()
