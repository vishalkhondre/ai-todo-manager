# Chapter 5 · Let it change the list

**Build Your First AI Agent, Test-First · 5 of 6 · about 45 minutes (estimate)**

“Remove the train task.” Your list contains both “Book the train” and “Check train times”. Which one should go? In this chapter you’ll give the assistant two tools: one to add a title and one to remove it. Then you’ll test what happens when the user needs to be more specific.

You’ll supply the assistant’s tool calls in a short script. The kernel will run the tools against the same in-memory list throughout the conversation. You can do the whole chapter without an Azure account.

## Pick up from chapter 4

If you already have chapter 4’s practice folder, open it in Bash. If you tried changing the code, use the original copy that passed 14 tests. To start fresh instead, run this block from a parent directory. You’ll need curl, uv, Python 3.12 and Bash (Linux, macOS or WSL). Choose an unused folder name.

```sh
(
  set -e
  mkdir edit-practice
  cd edit-practice
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/f0e8eef05e77248aa3c07727352ce33346812d03/course/checkpoints/04
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py scripted_turn.py test_scripted_turn.py live_turn.py test_live_turn.py pyproject.toml uv.lock; do
    curl -fsSLO "$checkpoint/$file"
  done
) && cd edit-practice
```

From either starting point, run the baseline. The first install needs internet access to download the locked packages. The tests themselves run offline.

```sh
uv sync --locked --python 3.12 &&
uv run --no-sync python -m unittest -v
```

Expect 14 passes. Keep the existing files. You’ll add three files alongside them.

## Decide when a task can be removed

Use the full title as the selection. Ignore capitalisation and spaces at either end when comparing it. A unique full title removes that task. A partial match returns the matching titles, even when there’s only one. If several tasks have the same full title, the tool leaves them all in place. This little app has no permanent task IDs to distinguish identical titles.

The task list already knows how to remove an item by its one-based position. The tool will look up that position itself, using the list as it stands when the request arrives. The user can reply with a title without having to remember whether it was item 1 or item 2.

## Write the tests and see one fail

Create **test_edit_tools.py**. The tests call the functions by their registered names, just as the rest of the app will. Read the test with the two train tasks first. It checks the list immediately after the ambiguous request, then checks it again after the user chooses.

```python
import unittest

from semantic_kernel import Kernel
from semantic_kernel.functions import KernelArguments

from edit_tools import register_edits
from tasks import TaskList


class EditTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = TaskList()
        self.kernel = Kernel()
        register_edits(self.kernel, self.tasks)

    async def call(self, name, **values):
        result = await self.kernel.invoke(
            plugin_name="Edits", function_name=name, arguments=KernelArguments(**values)
        )
        return result.value

    def test_write_tools_are_registered(self):
        self.assertIn("Edits", self.kernel.plugins)
        self.assertEqual(set(self.kernel.plugins["Edits"].functions), {"AddTask", "RemoveTask"})

    async def test_add_saves_the_title(self):
        self.assertEqual(await self.call("AddTask", title="  Book the train  "), "Added: Book the train")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train"])

    async def test_ambiguous_then_clarified(self):
        titles = ["Book the train", "Call Sam", "Check train times"]
        for title in titles:
            self.tasks.add(title)
        answer = await self.call("RemoveTask", query="train")
        self.assertEqual(answer, "Which task? Give its full title:\nBook the train\nCheck train times")
        self.assertEqual(self.tasks.list_tasks(), titles)
        self.assertEqual(await self.call("RemoveTask", query=" CHECK TRAIN TIMES "), "Removed: Check train times")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Call Sam"])
        self.tasks.add("  Pack the bags  ")
        await self.call("RemoveTask", query="Pack the bags")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Call Sam"])

    async def test_blank_inputs_leave_the_list_alone(self):
        self.tasks.add("Call Sam")
        self.assertEqual(await self.call("AddTask", title="  "), "Give the task a title.")
        self.assertEqual(await self.call("RemoveTask", query=" "), "Give me a title to look for.")
        self.assertEqual(self.tasks.list_tasks(), ["Call Sam"])

    async def test_unknown_title(self):
        self.tasks.add("Call Sam")
        self.assertEqual(await self.call("RemoveTask", query="train"), "No matching task.")
        self.assertEqual(self.tasks.list_tasks(), ["Call Sam"])

    async def test_duplicate_exact_title(self):
        self.tasks.add("Book the train")
        self.tasks.add("Book the train")
        self.assertIn("can't tell them apart", await self.call("RemoveTask", query="Book the train"))
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Book the train"])

    async def test_single_partial_title_needs_confirmation(self):
        self.tasks.add("Book the train")
        self.assertEqual(await self.call("RemoveTask", query="train"), "Which task? Give its full title:\nBook the train")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train"])
```

Create **edit_tools.py** with this starting point. It gives the test a function to import. It leaves the kernel empty so you can see what happens before the tools are registered.

```python
def register_edits(kernel, tasks):
    pass
```

```sh
uv run --no-sync python -m unittest -v test_edit_tools.EditTests.test_write_tools_are_registered
```

Expect one failing test. The assertion looks for `Edits` in the kernel’s plugins and doesn't find it. If you see an import error, check that the two new files are in the same folder as `tasks.py` before you continue.

## Register the two tools

Replace **edit_tools.py** with this version. The constructor stores one `TaskList` for both functions to use. Using a new list for every call would lose the task you just added.

```python
from semantic_kernel.functions import kernel_function


class EditTools:
    def __init__(self, tasks):
        self.tasks = tasks

    @kernel_function(name="AddTask", description="Add one task by its title.")
    def add_task(self, title: str) -> str:
        title = title.strip()
        if not title:
            return "Give the task a title."
        self.tasks.add(title)
        return f"Added: {title}"

    @kernel_function(name="RemoveTask", description="Remove one task by its full title. A partial title returns choices.")
    def remove_task(self, query: str) -> str:
        query = query.strip().casefold()
        if not query:
            return "Give me a title to look for."
        titles = self.tasks.list_tasks()
        exact = [i for i, title in enumerate(titles, 1) if title.strip().casefold() == query]
        if len(exact) == 1:
            removed = self.tasks.remove(exact[0])
            return f"Removed: {removed}"
        if exact:
            return "Several tasks have that exact title. I can't tell them apart."
        choices = [title for title in titles if query in title.casefold()]
        if not choices:
            return "No matching task."
        return "Which task? Give its full title:\n" + "\n".join(choices)


def register_edits(kernel, tasks):
    kernel.add_plugin(EditTools(tasks), plugin_name="Edits")
```

The exact-title check comes first. If “Book” and “Book tickets” are both saved, the full title “Book” selects the first task. If “Boo” is supplied, both titles come back as choices. Notice how only one branch calls `self.tasks.remove`. All the other branches return a message while the list stays as it was.

The chapter 4 example still registers just its reading tool. The new `register_edits` function gives this exercise its own pair of tools. Run the whole suite to check both paths.

```sh
uv run --no-sync python -m unittest -v
```

Expect **21 passes**. If the ambiguous-removal test fails, look at the assertion on the saved list as well as the assertion on the answer. A tool can ask a perfectly good question after it has already removed the wrong task.

## Follow a change through the conversation

Create **edit_demo.py**. Each turn pairs a user message with the tool request you want to test. For “Remove the train task” the script supplies the search term `train`. When the user responds with a full title, the script passes that title to the same tool. There’s no language parser or live model in this exercise.

```python
import asyncio
import json

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent, FunctionResultContent

from edit_tools import register_edits
from tasks import TaskList


async def exchange(kernel, history, question, call):
    history.add_user_message(question)
    history.add_assistant_message([call])
    result = await kernel.invoke(
        plugin_name=call.plugin_name,
        function_name=call.function_name,
        arguments=call.to_kernel_arguments(),
    )
    reply = FunctionResultContent.from_function_call_content_and_result(call, result)
    history.add_message(reply.to_chat_message_content())
    history.add_assistant_message(reply.result)
    return reply.result


async def main():
    tasks = TaskList()
    tasks.add("Book the train")
    kernel = Kernel()
    register_edits(kernel, tasks)
    history = ChatHistory()
    turns = [
        ("Add Check train times.", "AddTask", {"title": "Check train times"}),
        ("Remove the train task.", "RemoveTask", {"query": "train"}),
        ("Check train times.", "RemoveTask", {"query": "Check train times"}),
    ]
    for number, (question, name, arguments) in enumerate(turns, 1):
        call = FunctionCallContent(id=f"edit-{number}", name=f"Edits-{name}", arguments=json.dumps(arguments))
        answer = await exchange(kernel, history, question, call)
        print(f"User: {question}\nTool: {call.name} {call.arguments}\nAssistant: {answer}")
        print("Saved:", tasks.list_tasks())


if __name__ == "__main__":
    asyncio.run(main())
```

`call.to_kernel_arguments()` turns the request’s JSON fields into the arguments passed to the function. The result goes back into the conversation under the original call ID. For this demo the assistant repeats the returned text. The `Saved` line takes a separate look at the list.

Before running it, predict which two lines under `Saved` should be identical.

```sh
uv run --no-sync python edit_demo.py
```

```text
User: Add Check train times.
Tool: Edits-AddTask {"title": "Check train times"}
Assistant: Added: Check train times
Saved: ['Book the train', 'Check train times']
User: Remove the train task.
Tool: Edits-RemoveTask {"query": "train"}
Assistant: Which task? Give its full title:
Book the train
Check train times
Saved: ['Book the train', 'Check train times']
User: Check train times.
Tool: Edits-RemoveTask {"query": "Check train times"}
Assistant: Removed: Check train times
Saved: ['Book the train']
```

The first two lists match. The add succeeded, and the ambiguous request left both titles in place. Only the third turn removed “Check train times”. The list lives in this Python process, so running the command again starts from “Book the train”.

This check covers the query the tool actually receives. If a future model guesses a full title when the user only said “train”, the tool can’t tell it was a guess. An app that needs the user’s approval for every deletion would have to ask before it executes that call.

## Checkpoint and recovery

Compare your three new files with the [worked chapter 5 checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/ef9ce7ee03a0b6ec937639281bd58e567c5b8cab/course/checkpoints/05). To recover, start from a parent directory and use a new folder. This leaves your own edits in place.

```sh
(
  set -e
  mkdir edit-recovery
  cd edit-recovery
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/ef9ce7ee03a0b6ec937639281bd58e567c5b8cab/course/checkpoints/05
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py scripted_turn.py test_scripted_turn.py live_turn.py test_live_turn.py pyproject.toml uv.lock edit_tools.py test_edit_tools.py edit_demo.py; do
    curl -fsSLO "$checkpoint/$file"
  done
  uv sync --locked --python 3.12
  uv run --no-sync python -m unittest -v
  uv run --no-sync python edit_demo.py
)
```

Expect 21 passes and the same three-turn conversation. The block returns you to the parent folder. Use `cd edit-recovery` to work in the recovered copy.

## Try it

In your practice folder, copy `edit_demo.py` to `edit_fares.py`. In that copy replace every occurrence of `Check train times` with `Check train fares`. Run `uv run --no-sync python edit_fares.py`. Which line first contains the new title? Which turn removes it? You should see both titles after the second turn and only `Book the train` after the third. Keep the original checkpoint for chapter 6.

**Next.** What if the add tool replies “Done” but forgets to store anything? In [chapter 6](06-catch-a-false-success.md), you’ll use the saved list to catch that mistake.

[Back to the course map](../README.md)
