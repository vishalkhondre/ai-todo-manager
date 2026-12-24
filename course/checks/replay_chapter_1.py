"""Replay the chapter 1 code blocks with Python 3.12. No external packages required."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

COURSE = Path(__file__).resolve().parents[1]
LESSON = COURSE / "chapters/01-build-the-task-list.md"
CHECKPOINT = COURSE / "checkpoints/01"

# One row per test run, in the order the learner sees them.
EXPECTED = [
    (1, 1, "FAIL: test_add_then_list_in_order", "FAILED (failures=1)"),
    (0, 1, "OK"),
    (1, 3, "FAIL: test_listing_returns_a_copy", "FAILED (failures=1)"),
    (0, 3, "OK"),
    (1, 4, "AttributeError: 'TaskList' object has no attribute 'remove'", "FAILED (errors=1)"),
    (0, 4, "OK"),
    (1, 5, "(number=0)", "(number=-1)", "IndexError not raised", "FAILED (failures=2)"),
    (0, 5, "OK"),
]


def verify(folder, expected):
    status, count, *messages = expected
    run = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_tasks"],
                         cwd=folder, capture_output=True, text=True)
    transcript = run.stdout + run.stderr
    if run.returncode != status or any(text not in transcript for text in [f"Ran {count} test", *messages]):
        raise RuntimeError(transcript)
    noun = "test" if count == 1 else "tests"
    print(f"{folder.name}: {count} {noun}, {messages[-1]}")


def replay(root):
    folder = root / "task-list-practice"
    folder.mkdir()
    blocks = re.findall(r"^```(python|sh)\n(.*?)^```$", LESSON.read_text(), re.M | re.S)
    stage = 0
    for language, code in blocks:
        if language == "sh":
            if code.strip().splitlines() == ["python3.12 --version", "mkdir task-list-practice", "cd task-list-practice"]:
                continue
            if code.strip() != "python3.12 -m unittest -v test_tasks":
                raise ValueError(f"Unrecognised shell block: {code}")
            verify(folder, EXPECTED[stage])
            stage += 1
            continue
        is_test = code.startswith(("import unittest", "    def test_"))
        target = folder / ("test_tasks.py" if is_test else "tasks.py")
        if code.startswith(("class TaskList:", "import unittest")):
            target.write_text(code)
        else:
            current = target.read_text()
            method = code.partition("(")[0]
            # Each replacement in this lesson edits the last method of its class.
            start = current.find(method + "(")
            target.write_text((current[:start] if start >= 0 else current + "\n") + code)
    if stage != len(EXPECTED):
        raise ValueError(f"Expected {len(EXPECTED)} stages, got {stage}")
    recovered = root / "recovered"
    recovered.mkdir()
    for name in ("tasks.py", "test_tasks.py"):
        if (folder / name).read_text() != (CHECKPOINT / name).read_text():
            raise ValueError(f"Page-built {name} differs from checkpoint")
        shutil.copyfile(CHECKPOINT / name, recovered / name)
    verify(recovered, EXPECTED[-1])

    # A practice copy can gain tests without changing the five-test checkpoint.
    practice = root / "optional-exercise"
    shutil.copytree(recovered, practice)
    with (practice / "test_tasks.py").open("a") as tests:
        tests.write("""
    def test_duplicate_titles_have_separate_positions(self):
        tasks = TaskList()
        tasks.add("Read")
        tasks.add("Read")
        tasks.remove(2)
        self.assertEqual(tasks.list_tasks(), ["Read"])

    def test_cannot_remove_from_an_empty_list(self):
        tasks = TaskList()
        with self.assertRaises(IndexError):
            tasks.remove(1)
        self.assertEqual(tasks.list_tasks(), [])
""")
    verify(practice, (0, 7, "OK"))
    verify(folder, EXPECTED[-1])


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Run with Python 3.12, the version used in the lesson.")
    with tempfile.TemporaryDirectory() as scratch:
        replay(Path(scratch))
