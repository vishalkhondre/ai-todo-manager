"""Replay chapter 3 with the same locked, offline Python environment as chapter 2."""
from importlib.metadata import version
from pathlib import Path
import re
import shutil
import sys
import tempfile

from replay_chapter_2 import COURSE, execute, run_tests


def checkpoint_files(directory):
    return {p.name for p in directory.iterdir() if p.is_file()}


def replay(root):
    lesson, = (COURSE / "chapters").glob("03-*.md")
    text = lesson.read_text()
    blocks = re.findall(r"^```python\n(.*?)^```$", text, re.S | re.M)
    if len(blocks) != 3:
        raise ValueError("Expected full test file, red implementation and green implementation")
    start = COURSE / "checkpoints/02"
    end = COURSE / "checkpoints/03"
    folder = root / "practice"
    folder.mkdir()
    for name in checkpoint_files(start):
        shutil.copyfile(start / name, folder / name)
    run_tests(folder, 0, "Ran 7 tests", "OK")
    (folder / "test_scripted_turn.py").write_text(blocks[0])
    module = folder / "scripted_turn.py"
    module.write_text(blocks[1])
    target = "test_scripted_turn.ScriptedTurnTests.test_call_runs_once"
    if "python -m unittest -v " + target not in text:
        raise ValueError("The lesson's red test command changed")
    run_tests(folder, 1, "Ran 1 test", "FAIL: test_call_runs_once", "Awaited 0 times",
              "FAILED (failures=1)", target=target)
    module.write_text(blocks[2])
    run_tests(folder, 0, "Ran 9 tests", "OK")
    # Count reads at the far end of the real kernel dispatch as a separate check.
    code, output = execute(folder, """
import asyncio
from semantic_kernel import Kernel
from semantic_kernel.contents import FunctionCallContent
from scripted_turn import run_turn
from task_tools import register_tools
from tasks import TaskList

class CountingList(TaskList):
    reads = 0
    def list_tasks(self):
        self.reads += 1
        return super().list_tasks()
async def check():
    tasks = CountingList()
    kernel = Kernel()
    register_tools(kernel, tasks)
    tasks.add('Review the receipts')
    call = FunctionCallContent(id='review-91', name='Tasks-ListTasks', arguments='{}')
    history = await run_turn(kernel, 'Read my list', call)
    assert tasks.reads == 1
    assert [m.role.value for m in history] == ['user', 'assistant', 'tool', 'assistant']
    request, result = history[1].items[0], history[2].items[0]
    assert (request.id, result.id, result.name) == ('review-91', 'review-91', 'Tasks-ListTasks')
    assert result.result == '1. Review the receipts'
    assert history[3].content == 'Your tasks:\\n1. Review the receipts'
asyncio.run(check())
""")
    if code:
        raise RuntimeError(output)
    code, output = execute(folder, "runpy.run_module('scripted_turn', run_name='__main__')")
    expected_trace, = re.findall(r"^```text\n(.*?)^```$", text, re.S | re.M)
    if code or output != expected_trace:
        raise ValueError(f"CLI output differs from the lesson:\n{output}")
    if checkpoint_files(folder) != checkpoint_files(end):
        raise ValueError("Page-built file list differs from checkpoint")
    recovery = root / "recovery"
    recovery.mkdir()
    for name in checkpoint_files(end):
        if (folder / name).read_bytes() != (end / name).read_bytes():
            raise ValueError(f"Page-built {name} differs from checkpoint")
        shutil.copyfile(end / name, recovery / name)
    run_tests(recovery, 0, "Ran 9 tests", "OK")


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12) or version("semantic-kernel") != "1.48.0":
        raise SystemExit("Use Python 3.12 with the locked chapter dependencies")
    with tempfile.TemporaryDirectory() as scratch:
        replay(Path(scratch))
