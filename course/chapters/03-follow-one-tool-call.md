# Chapter 3 · Follow one tool call

**Build Your First AI Agent, Test-First · 3 of 6 · about 35 minutes (estimate)**

Someone asks, “What is on my list?” In chapter 2 you chose the tool yourself. This time you’ll start with a scripted assistant request that names the tool. Your Python code must dispatch that request, put the tool’s answer in the conversation, and give the user a readable reply. You can see each step without a model account or an API key.

## Start from seven passing tests

Use Bash on Linux, macOS or Windows with WSL. You’ll need Python 3.12 and uv. A fresh install also needs curl and internet access for the checkpoint and packages.

**Continuing from chapter 2?** Open the folder containing your seven passing tests, `task_tools.py`, `pyproject.toml` and `uv.lock`. Keep your existing environment and skip the download block. If you kept alternative implementations, work in a copy first.

**Joining here?** Start in a parent directory where you can make a new folder. Run the whole block. It downloads the six files from the finished chapter 2 revision.

```sh
(
  set -e
  mkdir scripted-turn-practice
  cd scripted-turn-practice
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/3fc19f202e1e31de238de36917c8fb64a9900ef4/course/checkpoints/02
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py pyproject.toml uv.lock; do
    curl -fsSLO "$checkpoint/$file"
  done
) && cd scripted-turn-practice
```

Continue only when all six files are present. If a download failed, keep the partial folder and choose a new folder name in all three places before retrying.

**From either starting point**, run the following in the practice folder. If you already have the chapter 2 environment, uv reuses its installed packages. This chapter adds no dependencies.

```sh
uv sync --locked --python 3.12 &&
uv run --no-sync python -m unittest -v
```

Look for `Ran 7 tests` and `OK`. Keep using this folder.

## What belongs in the conversation?

For one question, keep four messages in order.

| Role | What the message carries |
| --- | --- |
| User | The question about the task list |
| Assistant | A structured request naming `Tasks-ListTasks` with empty arguments and a call ID |
| Tool | The current list and the ID of the request it answers |
| Assistant | The answer the user reads, built from the tool’s returned text |

Semantic Kernel represents the request with `FunctionCallContent` and the reply with `FunctionResultContent`. The call ID belongs to the request. If the request says `request-42`, its reply must carry `request-42` too. The ID and the tool name serve different purposes. Several requests can all name the same tool.

## Write the tests first

Create **test_scripted_turn.py** in your practice folder. Leave the chapter 2 files as they are.

```python
import unittest
from unittest.mock import patch

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent, FunctionResultContent

from scripted_turn import run_turn
from task_tools import register_tools
from tasks import TaskList


class ScriptedTurnTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.kernel = Kernel()
        self.tasks = TaskList()
        register_tools(self.kernel, self.tasks)
        self.call = FunctionCallContent(id="request-42", name="Tasks-ListTasks", arguments="{}")

    async def test_call_runs_once(self):
        with patch.object(Kernel, "invoke", autospec=True, side_effect=Kernel.invoke) as invoke:
            history = await run_turn(self.kernel, "List my tasks", self.call)
            invoke.assert_awaited_once()
        self.assertIsInstance(history, ChatHistory)
        self.assertEqual([m.role.value for m in history.messages], ["user", "assistant", "tool", "assistant"])
        self.assertEqual(history[0].content, "List my tasks")
        request = history[1].items[0]
        reply = history[2].items[0]
        self.assertIsInstance(request, FunctionCallContent)
        self.assertEqual(request.arguments, "{}")
        self.assertIsInstance(reply, FunctionResultContent)
        self.assertEqual((request.name, request.id), ("Tasks-ListTasks", "request-42"))
        self.assertEqual(reply.id, request.id)
        self.assertEqual(reply.result, "No tasks yet!")

    async def test_answer_uses_current_tool_result(self):
        for title in ("Book the train", "Collect the parcel"):
            self.tasks.add(title)
            history = await run_turn(self.kernel, "List my tasks", self.call)
            expected = "\n".join(f"{i}. {t}" for i, t in enumerate(self.tasks.list_tasks(), 1))
            self.assertEqual(history[2].items[0].result, expected)
            self.assertEqual(history[3].content, f"Your tasks:\n{expected}")
```

The first test watches `Kernel.invoke`. The `patch.object` block counts awaits, and `side_effect=Kernel.invoke` forwards each call to the original implementation. The real registered tool still runs. Seeing one tool message alone wouldn’t catch a dispatch that ran twice and discarded the first result.

The second test starts with one title, then adds another and asks again. The titles come from the test’s own list. A final answer copied from a canned transcript will fail when that list changes.

## Record the request and watch the test fail

Create **scripted_turn.py** with this first version. It records the user and assistant messages and stops there.

```python
from semantic_kernel.contents import ChatHistory


async def run_turn(kernel, question, call):
    history = ChatHistory()
    history.add_user_message(question)
    history.add_assistant_message([call])
    return history
```

```sh
uv run --no-sync python -m unittest -v test_scripted_turn.ScriptedTurnTests.test_call_runs_once
```

Look for one failed test and the assertion that `invoke` was awaited zero times. Recording a request hasn’t executed the tool. If you get an import error, check both filenames and the chapter 2 environment before changing the implementation.

## Dispatch once and record the answer

Replace the entire contents of **scripted_turn.py** with this version.

```python
import asyncio

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent, FunctionResultContent

from task_tools import register_tools
from tasks import TaskList


async def run_turn(kernel, question, call):
    history = ChatHistory()
    history.add_user_message(question)
    history.add_assistant_message([call])

    result = await kernel.invoke(
        plugin_name=call.plugin_name,
        function_name=call.function_name,
        arguments=call.to_kernel_arguments(),
    )
    reply = FunctionResultContent.from_function_call_content_and_result(call, result)
    history.add_message(reply.to_chat_message_content())
    history.add_assistant_message(f"Your tasks:\n{reply.result}")
    return history


async def main():
    tasks = TaskList()
    tasks.add("Collect the parcel")
    kernel = Kernel()
    register_tools(kernel, tasks)
    call = FunctionCallContent(id="list-1", name="Tasks-ListTasks", arguments="{}")
    history = await run_turn(kernel, "What is on my list?", call)
    for message in history.messages:
        item = message.items[0]
        if isinstance(item, FunctionCallContent):
            print(f"assistant requests {item.name} {item.arguments} [{item.id}]")
        elif isinstance(item, FunctionResultContent):
            print(f"tool replies [{item.id}]: {item.result}")
        else:
            print(f"{message.role.value}: {message.content}")


if __name__ == "__main__":
    asyncio.run(main())
```

`run_turn` reads the plugin name, function name and arguments from the request. `await kernel.invoke(...)` runs the registered tool. The SDK’s result constructor takes that same request and its real result, so the tool message keeps the original ID. Only then does the script construct the assistant’s final message from `reply.result`.

The sample supplies the assistant’s request and formats its closing sentence in Python. No model has interpreted the question. Chapter 4 uses these same messages to test an Azure connector offline. Each call to `run_turn` here starts a fresh history for one question.

```sh
uv run --no-sync python -m unittest -v
```

Expect **nine passing tests**. Now inspect one conversation.

```sh
uv run --no-sync python scripted_turn.py
```

```text
user: What is on my list?
assistant requests Tasks-ListTasks {} [list-1]
tool replies [list-1]: 1. Collect the parcel
assistant: Your tasks:
1. Collect the parcel
```

The matching brackets show which call the tool answered. The final two lines are one assistant message whose content contains a newline. Four messages produced five printed lines.

## Checkpoint and recovery

Compare your two new Python files with the [chapter 3 checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/fb0fd0567584a04e52ae2a2410b0c45117b21d3d/course/checkpoints/03). If you want a working copy, start in a parent directory and use a new folder. Keep your original work available for comparison.

```sh
(
  set -e
  mkdir scripted-turn-recovery
  cd scripted-turn-recovery
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/fb0fd0567584a04e52ae2a2410b0c45117b21d3d/course/checkpoints/03
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py pyproject.toml uv.lock scripted_turn.py test_scripted_turn.py; do
    curl -fsSLO "$checkpoint/$file"
  done
  uv sync --locked --python 3.12
  uv run --no-sync python -m unittest -v
)
```

Expect nine passes. When the block finishes, your shell is back in the parent directory. Use `cd scripted-turn-recovery` if you want to continue from the recovered copy.

## Try it

In a separate copy of the practice folder, change `id="list-1"` in `main` to `id="list-2"` and replace “Collect the parcel” with a task of your own. Run the script again. Both bracketed IDs should change together. Both the tool output and the final message should show your title. Return to the original nine-test folder before starting the next chapter.

**Next.** [Chapter 4 · Connect a real model](04-connect-a-real-model.md) uses the Azure connector and includes an optional live call. Keep this offline trace as a reference for what should happen after a model requests a tool.

[Back to the course map](../README.md)
