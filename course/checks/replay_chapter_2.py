"""Replay chapter 2 with its locked Python 3.12 environment. No model service needed."""
import doctest
import importlib.metadata
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

COURSE = Path(__file__).resolve().parents[1]
CHECKPOINT = COURSE / "checkpoints/02"
LESSON = COURSE / "chapters/02-give-the-agent-one-tool.md"
# Allow asyncio's local event-loop socket pair. Reject name lookup and network traffic.
OFFLINE = """
import runpy
import sys
def offline(event, args):
    if event in {'socket.getaddrinfo', 'socket.gethostbyname', 'socket.connect',
                 'socket.sendto', 'socket.sendmsg'}:
        print('Unexpected network attempt:', event, file=sys.stderr)
        raise RuntimeError(event)
sys.addaudithook(offline)

"""


def execute(folder, program):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("AZURE_", "OPENAI_", "ANTHROPIC_"))}
    env.pop("PYTHONPATH", None)
    run = subprocess.run([sys.executable, "-B", "-c", OFFLINE + program], cwd=folder,
                         env=env, capture_output=True, text=True, timeout=120)
    text = run.stdout + run.stderr
    if "Unexpected network attempt:" in text:
        raise RuntimeError(text)
    return run.returncode, text


def run_tests(folder, status, *expected, target=None):
    args = ["unittest", "-v"] + ([target] if target else [])
    program = f"sys.argv = {args!r}\nrunpy.run_module('unittest', run_name='__main__')"
    exit_code, text = execute(folder, program)
    if exit_code != status or any(token not in text for token in expected):
        raise RuntimeError(text)
    print("Verified:", ", ".join(expected))


def replay(folder):
    blocks = re.findall(r"^```python\n(.*?)^```$", LESSON.read_text(), re.S | re.M)
    if len(blocks) != 3:
        raise ValueError(f"Expected the test, interim plugin and finished plugin. Found {len(blocks)}.")
    for name in ("tasks.py", "test_tasks.py"):
        shutil.copyfile(COURSE / "checkpoints/01" / name, folder / name)
    run_tests(folder, 0, "Ran 5 tests", "OK")
    (folder / "test_task_tools.py").write_text(blocks[0])
    (folder / "task_tools.py").write_text(blocks[1])
    run_tests(folder, 1, "Ran 1 test", "FAIL: test_only_list_tasks_is_available",
              "AssertionError:", "FAILED (failures=1)",
              target="test_task_tools.RegisteredToolTests.test_only_list_tasks_is_available")
    (folder / "task_tools.py").write_text(blocks[2])
    run_tests(folder, 0, "Ran 7 tests", "OK")
    prompt = re.search(r"^```pycon\n(.*?)^```$", LESSON.read_text(), re.M | re.S)[1]
    examples = doctest.DocTestParser().get_examples(prompt)
    for empty in (False, True):
        lines = [e.source.strip() for e in examples if e.source.strip() != "exit()"
                 and not (empty and e.source.startswith("tasks.add("))]
        program = "import asyncio\nasync def demo():\n" + "".join("    " + line + "\n" for line in lines)
        code, output = execute(folder, program + "asyncio.run(demo())")
        expected = "".join(e.want for e in examples)
        if empty:
            expected = expected.replace("1. Book the train\n2. Call Sam", "No tasks yet!")
        if code or output != expected:
            raise RuntimeError(output)
        print("Verified prompt output:", output.strip())
    for name in ("tasks.py", "test_tasks.py", "task_tools.py", "test_task_tools.py"):
        if (folder / name).read_text() != (CHECKPOINT / name).read_text():
            raise ValueError(f"Page-built {name} differs from checkpoint")


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12) or importlib.metadata.version("semantic-kernel") != "1.48.0":
        raise SystemExit("Use the chapter 2 environment: Python 3.12 and semantic-kernel==1.48.0")
    with tempfile.TemporaryDirectory() as scratch:
        replay(Path(scratch))
