"""Replay the final chapter using Python 3.12 and the course's locked environment."""
from importlib.metadata import version
from pathlib import Path
import re
import shutil
import sys
import tempfile

from replay_chapter_2 import COURSE, execute, run_tests
from replay_chapter_3 import checkpoint_files

TEST = "test_add_conversation.AddConversationTests.test_add_changes_the_saved_list_once"


def replace_add(module, method):
    current = module.read_text()
    start = current.index('    @kernel_function(name="AddTask"')
    end = current.index('    @kernel_function(name="RemoveTask"', start)
    module.write_text(current[:start] + method.rstrip("\n") + "\n\n" + current[end:])


def transcript(folder, expected):
    status, output = execute(folder, "runpy.run_module('add_conversation', run_name='__main__')")
    if status or output != expected:
        raise RuntimeError(f"Transcript differed in {folder.name}:\n{output}")


def check_state(folder, should_save):
    # A different title and pre-existing task keep a hard-coded demo from passing.
    program = """
import asyncio
from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory
from add_conversation import add_turn
from edit_tools import register_edits
from tasks import TaskList
tasks = TaskList()
tasks.add('Call the plumber')
kernel, history = Kernel(), ChatHistory()
register_edits(kernel, tasks)
answer = asyncio.run(add_turn(kernel, history, 'Repair the shelf'))
assert [m.role.value for m in history] == ['user', 'assistant', 'tool', 'assistant']
assert history[1].items[0].id == history[2].items[0].id
assert history[1].items[0].name == 'Edits-AddTask'
assert history[2].items[0].result == history[3].content == answer
"""
    expected = ["Call the plumber", "Repair the shelf"] if should_save else ["Call the plumber"]
    status, output = execute(folder, program + f"assert tasks.list_tasks() == {expected!r}")
    if status:
        raise RuntimeError(output)


def replay(root):
    source, = (COURSE / "chapters").glob("06-*.md")
    page = source.read_text()
    python = re.findall(r"^```python\n(.*?)^```$", page, re.M | re.S)
    traces = re.findall(r"^```text\n(.*?)^```$", page, re.M | re.S)
    if len(python) != 4 or len(traces) != 2:
        raise ValueError("Expected four implementation/test blocks and two demo transcripts")
    start, end = COURSE / "checkpoints/05", COURSE / "checkpoints/06"
    folder = root / "practice"
    folder.mkdir()
    for name in checkpoint_files(start):
        shutil.copyfile(start / name, folder / name)
    run_tests(folder, 0, "Ran 21 tests", "OK")
    (folder / "add_conversation.py").write_text(python[0])
    module = folder / "edit_tools.py"
    replace_add(module, python[1])
    transcript(folder, traces[0])
    check_state(folder, False)
    (folder / "test_add_conversation.py").write_text(python[2])
    run_tests(folder, 1, "Ran 1 test", "FAIL: test_add_changes_the_saved_list_once",
              "AssertionError:", "FAILED (failures=1)", target=TEST)
    replace_add(module, python[3])
    run_tests(folder, 0, "Ran 1 test", "OK", target=TEST)
    transcript(folder, traces[1])
    check_state(folder, True)
    run_tests(folder, 0, "Ran 22 tests", "OK")
    if checkpoint_files(folder) != checkpoint_files(end):
        raise ValueError("Page-built file list differs from checkpoint")
    for name in checkpoint_files(end):
        if (folder / name).read_bytes() != (end / name).read_bytes():
            raise ValueError(f"Page-built {name} differs from checkpoint")
    # The conversation test must still catch a tool that says it saved once but adds twice.
    line = "        self.tasks.add(title)\n"
    if module.read_text().count(line) != 1:
        raise ValueError("Could not locate the real append for the double-add experiment")
    module.write_text(module.read_text().replace(line, line * 2))
    run_tests(folder, 1, "Ran 1 test", "FAIL: test_add_changes_the_saved_list_once",
              "FAILED (failures=1)", target=TEST)


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12) or version("semantic-kernel") != "1.48.0":
        raise SystemExit("Use the course's locked Python 3.12 environment")
    with tempfile.TemporaryDirectory() as root:
        replay(Path(root))
