"""Rebuild chapter 5 from its Markdown in a fresh copy of the chapter 4 checkpoint."""
from importlib.metadata import version
from pathlib import Path
import re
import shutil
import sys
import tempfile

from replay_chapter_2 import COURSE, execute, run_tests
from replay_chapter_3 import checkpoint_files
from replay_chapter_4 import WIRE_CHECK


def probe(folder, source):
    status, output = execute(folder, source)
    if status:
        raise RuntimeError(output)
    return output


def apply_lesson(folder, text, blocks):
    if len(blocks) != 4:
        raise ValueError("Expected tests, starter plugin, finished plugin and demo")
    (folder / "test_edit_tools.py").write_text(blocks[0])
    module = folder / "edit_tools.py"
    module.write_text(blocks[1])
    target = "test_edit_tools.EditTests.test_write_tools_are_registered"
    if "python -m unittest -v " + target not in text:
        raise ValueError("The focused red command changed")
    run_tests(folder, 1, "Ran 1 test", "FAIL: test_write_tools_are_registered",
              "AssertionError:", "Edits", "FAILED (failures=1)", target=target)
    module.write_text(blocks[2])
    run_tests(folder, 0, "Ran 21 tests", "OK")
    (folder / "edit_demo.py").write_text(blocks[3])
    output = probe(folder, "runpy.run_module('edit_demo', run_name='__main__')")
    transcripts = re.findall(r"^```text\n(.*?)^```$", text, re.S | re.M)
    if transcripts != [output]:
        raise ValueError("Demo transcript differs from the lesson:\n" + output)
    probe(folder, EDIT_PROBE)


EDIT_PROBE = """
import asyncio
from semantic_kernel import Kernel
from semantic_kernel.functions import KernelArguments
from tasks import TaskList
from edit_tools import register_edits

async def check():
    items = TaskList()
    kernel = Kernel()
    register_edits(kernel, items)
    async def call(name, **args):
        result = await kernel.invoke(plugin_name='Edits', function_name=name,
                                     arguments=KernelArguments(**args))
        return str(result)
    titles = ['Buy a train pass', 'Cancel the train pass', 'Pack shoes']
    for title in titles:
        await call('AddTask', title=title)
    assert items.list_tasks() == titles
    reply = await call('RemoveTask', query=' train PASS ')
    assert items.list_tasks() == titles and all(title in reply for title in titles[:2]), reply
    await call('RemoveTask', query='shoes')
    assert items.list_tasks() == titles
    await call('RemoveTask', query='  CANCEL THE TRAIN PASS ')
    assert items.list_tasks() == [titles[0], titles[2]]
    await call('AddTask', title=titles[0])
    await call('RemoveTask', query=titles[0])
    assert items.list_tasks() == [titles[0], titles[2], titles[0]]
    items.add('  Earlier title  ')
    await call('RemoveTask', query='EARLIER TITLE')
    assert items.list_tasks() == [titles[0], titles[2], titles[0]]
asyncio.run(check())
"""


def replay(root):
    lesson, = (COURSE / "chapters").glob("05-*.md")
    text = lesson.read_text()
    blocks = re.findall(r"^```python\n(.*?)^```$", text, re.S | re.M)
    start, end = COURSE / "checkpoints/04", COURSE / "checkpoints/05"
    folder = root / "practice"
    folder.mkdir()
    for name in checkpoint_files(start):
        shutil.copyfile(start / name, folder / name)
    run_tests(folder, 0, "Ran 14 tests", "OK")
    apply_lesson(folder, text, blocks)
    probe(folder, WIRE_CHECK)
    if checkpoint_files(folder) != checkpoint_files(end):
        raise ValueError("Page-built file list differs from chapter 5 checkpoint")
    recovery = root / "recovery"
    recovery.mkdir()
    for name in checkpoint_files(end):
        if (folder / name).read_bytes() != (end / name).read_bytes():
            raise ValueError(f"Page-built {name} differs from checkpoint")
        shutil.copyfile(end / name, recovery / name)
    run_tests(recovery, 0, "Ran 21 tests", "OK")


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12) or version("semantic-kernel") != "1.48.0":
        raise SystemExit("Use the course's locked Python 3.12 environment")
    with tempfile.TemporaryDirectory() as root:
        replay(Path(root))
