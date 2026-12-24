# Chapter 6 · Catch a false success

**Build Your First AI Agent, Test-First · 6 of 6 · about 45 minutes (estimate)**

You ask the assistant to add “Send the invoice”. It replies “Done”. Later you open the list and the task is missing. Where would you put a test to catch that?

In chapter 5 you tested `AddTask` through the kernel. Here you’ll go one step further: send a scripted request through the conversation code, wait for the assistant’s reply, then read the list. You’ll introduce the bug on purpose, watch the new test fail and repair the tool. You can finish the chapter without an Azure key.

## Start with the chapter 5 checkpoint

If you’re continuing from chapter 5, open your original practice folder in Bash. If you want a fresh copy, run the following block from a parent directory. Choose an unused folder name. You’ll need curl, uv and Python 3.12 in Bash on Linux, macOS or WSL.

```sh
(
  set -e
  mkdir false-success-practice
  cd false-success-practice
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/ef9ce7ee03a0b6ec937639281bd58e567c5b8cab/course/checkpoints/05
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py scripted_turn.py test_scripted_turn.py live_turn.py test_live_turn.py edit_tools.py test_edit_tools.py edit_demo.py pyproject.toml uv.lock; do
    curl --retry 3 -fsSLO "$checkpoint/$file"
  done
) && cd false-success-practice
```

Run the baseline from your practice folder. Downloading the locked packages the first time needs internet access. The conversation and its tests run offline.

```sh
uv sync --locked --python 3.12 &&
uv run --no-sync python -m unittest -v
```

Expect **21 passes**. If this run fails, fix the starting folder before introducing the bug. First you’ll add two files and temporarily change one method in `edit_tools.py`. At the end you’ll add a terminal prompt and its tests.

## Replay one add request

Create **add_conversation.py**. It reuses chapter 5’s `exchange`, which sends the tool request through the kernel, ties the result to the request ID and copies the result into the assistant’s reply. Passing in the kernel lets the test register the tool with a list it can inspect afterwards.

```python
import asyncio
import json
from uuid import uuid4

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent

from edit_demo import exchange
from edit_tools import register_edits
from tasks import TaskList


async def add_turn(kernel, history, title):
    call = FunctionCallContent(
        id=uuid4().hex,
        name="Edits-AddTask",
        arguments=json.dumps({"title": title}),
    )
    return await exchange(kernel, history, f"Add a task called '{title}'.", call)


async def main():
    tasks = TaskList()
    tasks.add("Buy milk")
    kernel = Kernel()
    register_edits(kernel, tasks)
    history = ChatHistory()
    title = "Send the invoice"
    print("Before:", tasks.list_tasks())
    answer = await add_turn(kernel, history, title)
    print("User:", history.messages[0].content)
    print("Assistant:", answer)
    print("After:", tasks.list_tasks())


if __name__ == "__main__":
    asyncio.run(main())
```

The request is scripted so that you can replay the same action after changing one line of the tool. The program prints the reply and the list separately. Each time you launch it, the list starts with one task, “Buy milk”.

## Reproduce the bug

Open **edit_tools.py**. Inside `class EditTools`, replace only the `AddTask` decorator and the `add_task` method beneath it with the block below. Keep its indentation. Leave `RemoveTask` and `register_edits` in place. The blank-title check still works, but a valid title now reaches `return "Done"` without changing the list.

```python
    @kernel_function(name="AddTask", description="Add one task by its title.")
    def add_task(self, title: str) -> str:
        title = title.strip()
        if not title:
            return "Give the task a title."
        return "Done"
```

Predict the last line before you run this command.

```sh
uv run --no-sync python add_conversation.py
```

```text
Before: ['Buy milk']
User: Add a task called 'Send the invoice'.
Assistant: Done
After: ['Buy milk']
```

The tool really ran. Its answer made it all the way back to the user. The clue is in `After`: it still contains only the milk. A test that just expects the word “Done” would pass here.

## Make the missing task fail a test

Create **test_add_conversation.py**. It keeps a copy of the starting list, sends one add request, and reads the same `TaskList` that you gave the registered tool. In this project `list_tasks()` returns a copy, so `before` keeps its original contents.

```python
import unittest

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory

from add_conversation import add_turn
from edit_tools import register_edits
from tasks import TaskList


class AddConversationTests(unittest.IsolatedAsyncioTestCase):
    async def test_add_changes_the_saved_list_once(self):
        tasks = TaskList()
        tasks.add("Buy milk")
        before = tasks.list_tasks()
        kernel = Kernel()
        register_edits(kernel, tasks)

        title = "Send the invoice"
        await add_turn(kernel, ChatHistory(), title)

        self.assertEqual(tasks.list_tasks(), before + [title])
```

Run just this test while the tool is still broken.

```sh
uv run --no-sync python -m unittest -v test_add_conversation.AddConversationTests.test_add_changes_the_saved_list_once
```

Expect **one failure**. The useful line is `AssertionError: Lists differ: ['Buy milk'] != ['Buy milk', 'Send the invoice']`. The left side is what the list contains after the conversation. The right side is what one successful add should have left behind. If the test passes already, check that you edited the copy of `edit_tools.py` in your practice folder. If it reports an import error, check your two new filenames first.

Why compare the entire list? A check such as `title in tasks.list_tasks()` would also pass if the tool added the title twice or removed the milk. The comparison checks both the new task and the one you already had. If the tool saved the right title but told the user it failed, this state check would still pass. You would need a separate assertion on the reply to catch that. Chapter 5’s tool-level tests would also flag the broken tool. This test keeps exercising the whole add turn if the way the assistant dispatches a request changes later.

## Fix the tool and replay the conversation

In **edit_tools.py**, replace the same decorator and method with the working chapter 5 version. The write happens before the reply.

```python
    @kernel_function(name="AddTask", description="Add one task by its title.")
    def add_task(self, title: str) -> str:
        title = title.strip()
        if not title:
            return "Give the task a title."
        self.tasks.add(title)
        return f"Added: {title}"
```

Run the focused test again, then the whole suite, then the same conversation.

```sh
uv run --no-sync python -m unittest -v test_add_conversation.AddConversationTests.test_add_changes_the_saved_list_once &&
uv run --no-sync python -m unittest -v &&
uv run --no-sync python add_conversation.py
```

Expect **one pass** from the focused test and **22 passes** from the whole suite. The conversation now prints:

```text
Before: ['Buy milk']
User: Add a task called 'Send the invoice'.
Assistant: Added: Send the invoice
After: ['Buy milk', 'Send the invoice']
```

The second title is present exactly once. The checkpoint gives you a regression test for this path. The test reads state while the process is running; closing the program still clears this in-memory list.

## Use all three tools in one terminal session

So far each demo has supplied its own questions and started with its own list. Now keep one list open and choose what happens to it. You’ll type `show`, `add TITLE` or `remove TITLE`. Python uses the first word to select the tool. The optional Azure example in chapter 4 is where a model makes that choice.

Create **test_terminal.py**. The first test adds two tasks, asks to remove an ambiguous one, then specifies which one to remove. It reads the remaining title through the registered list tool and checks the underlying list. The second test tries an incomplete command.

```python
import unittest

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory

from edit_tools import register_edits
from task_tools import register_tools
from tasks import TaskList
from terminal import HELP, handle_command


class TerminalTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = TaskList()
        self.kernel = Kernel()
        register_tools(self.kernel, self.tasks)
        register_edits(self.kernel, self.tasks)
        self.history = ChatHistory()

    async def enter(self, line):
        return await handle_command(self.kernel, self.history, line)

    async def test_commands_share_one_list(self):
        await self.enter("add Book the train")
        await self.enter("add Check train times")
        self.assertEqual(await self.enter("show"), "1. Book the train\n2. Check train times")

        self.assertIn("Which task?", await self.enter("remove train"))
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Check train times"])
        await self.enter("remove Check train times")
        self.assertEqual(await self.enter("show"), "1. Book the train")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train"])

    async def test_incomplete_command_preserves_tasks(self):
        self.tasks.add("Buy milk")
        self.assertEqual(await self.enter("remove"), HELP)
        self.assertEqual(self.tasks.list_tasks(), ["Buy milk"])
```

Run `uv run --no-sync python -m unittest -v test_terminal` now. Expect an import error naming `terminal`: you have written its first caller and the module doesn’t exist yet.

Create **terminal.py** alongside the tests. Register both plugins against the same `TaskList`. If they receive different lists, the add can succeed and the next `show` will still be empty. Each command goes through the same `exchange` you tested above.

```python
import asyncio
import json
from uuid import uuid4

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent

from edit_demo import exchange
from edit_tools import register_edits
from task_tools import register_tools
from tasks import TaskList


HELP = "Commands: show, add TITLE, remove TITLE, quit"


async def handle_command(kernel, history, line):
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return HELP
    command = parts[0].lower()
    value = parts[1] if len(parts) == 2 else ""
    if command == "show" and not value:
        name, arguments = "Tasks-ListTasks", {}
    elif command == "add" and value:
        name, arguments = "Edits-AddTask", {"title": value}
    elif command == "remove" and value:
        name, arguments = "Edits-RemoveTask", {"query": value}
    else:
        return HELP
    call = FunctionCallContent(id=uuid4().hex, name=name, arguments=json.dumps(arguments))
    return await exchange(kernel, history, line, call)


async def main():
    tasks = TaskList()
    kernel = Kernel()
    register_tools(kernel, tasks)
    register_edits(kernel, tasks)
    history = ChatHistory()
    print(HELP)
    while True:
        try:
            line = input("> ")
        except EOFError:
            break
        if line.strip().lower() == "quit":
            break
        print(await handle_command(kernel, history, line))


if __name__ == "__main__":
    asyncio.run(main())
```

Run the tests, then start the prompt.

```sh
uv run --no-sync python -m unittest -v &&
uv run --no-sync python terminal.py
```

Expect **24 passes**. At the prompt, type the words after each `>` below. After the tool asks which task you mean, use `remove` again with the full title. Type `quit` to return to your shell.

```text
Commands: show, add TITLE, remove TITLE, quit
> add Book the train
Added: Book the train
> add Check train times
Added: Check train times
> remove train
Which task? Give its full title:
Book the train
Check train times
> remove Check train times
Removed: Check train times
> show
1. Book the train
> quit
```

Try your own titles before quitting. Each new session starts with an empty list.

## Checkpoint and recovery

Compare your files with the [worked chapter 6 checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/0c74bc73274151f02199196bcb4b2813455edaa5/course/checkpoints/06). If you need to start over, open a terminal in a parent directory and run this block with an unused folder name. Your practice folder stays available for comparison.

```sh
(
  set -e
  mkdir false-success-recovery
  cd false-success-recovery
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/0c74bc73274151f02199196bcb4b2813455edaa5/course/checkpoints/06
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py scripted_turn.py test_scripted_turn.py live_turn.py test_live_turn.py edit_tools.py test_edit_tools.py edit_demo.py pyproject.toml uv.lock add_conversation.py test_add_conversation.py terminal.py test_terminal.py; do
    curl --retry 3 -fsSLO "$checkpoint/$file"
  done
  uv sync --locked --python 3.12
  uv run --no-sync python -m unittest -v
  uv run --no-sync python add_conversation.py
)
```

If GitHub returns HTTP 429, it is limiting downloads. If the retries run out, wait before trying again. Open the recovery folder, set `checkpoint` to the same URL, then rerun the download loop starting with the failed filename and the names that follow it. That replaces any incomplete file. Run the three `uv` commands once the downloads finish.

Expect 24 passes and the repaired conversation. The block ends in the parent directory. Use `cd false-success-recovery` to work in the recovered copy.

## Try it: make the tool save twice

Use a separate recovered copy for this experiment. In `edit_tools.py`, duplicate the line `self.tasks.add(title)` inside `add_task`. Leave the reply alone. Run the focused test again. This time it should show **two** “Send the invoice” entries on the left and **one** on the right. Delete the extra line and rerun the test. It should pass. You’ve now seen the same assertion catch both a missing write and a repeated one.

## Finish the course

You can now show, add and remove tasks in one terminal session. You’ve also seen how to check a change independently when a tool reports success. For another small feature, try renaming a task. Start with two saved titles. Write down exactly what both should be after the rename, then turn that example into a test before adding the tool.

[Back to the course map](../README.md)
