# Chapter 2 · Give the agent one tool

**Build Your First AI Agent, Test-First · 2 of 6 · about 30 minutes (estimate)**

Imagine asking an assistant, “What’s on my list?” Chapter 1 already gave Python the answer. Today you’ll make that answer available through one named tool, **ListTasks**. You’ll call the tool yourself and check exactly what comes back. In chapter 3 a scripted model response will request the same call.

## Pick up your task list

Use a Bash terminal on Linux, macOS or Windows with WSL. You need Python 3.12, curl and [uv](https://docs.astral.sh/uv/getting-started/installation/). The first install downloads Python packages. The tool itself runs locally without an Azure account, a key, a deployment, or a .env file.

**Continuing from chapter 1?** Open your original five-test practice folder, with `tasks.py` and `test_tasks.py` side by side. Keep the optional exercise in its separate folder. Skip the fresh-start block.

**Joining here?** From a directory where `one-tool-practice` does not already exist, run:

```sh
mkdir one-tool-practice &&
cd one-tool-practice &&
start=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/c3a14dbf8cfb2d753c421bcbb813888ea85320c2/course/checkpoints/01 &&
curl -fsSLO "$start/tasks.py" &&
curl -fsSLO "$start/test_tasks.py"
```

If a fresh-start command fails, stop there and resolve it before continuing. From either starting point, run:

```sh
python3.12 -m unittest -v test_tasks
```

Expect five passing tests. Next download the two dependency files into this same folder. Use a separate practice folder if yours already contains a different Python project. The lock records the SDK and the packages it depends on.

```sh
checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/3fc19f202e1e31de238de36917c8fb64a9900ef4/course/checkpoints/02
curl -fsSLO "$checkpoint/pyproject.toml" &&
curl -fsSLO "$checkpoint/uv.lock" &&
uv sync --locked --python 3.12
```

The commands below use that installed environment. `--no-sync` skips dependency setup on each run.

## What should the kernel be able to see?

A plugin is a group of functions. We’ll call our plugin `Tasks`. Its one tool, `ListTasks`, takes no arguments. It reads the list supplied when the plugin was created. The description tells a future caller what the tool does. Adding and removing tasks stay ordinary Python operations for now.

Create **test_task_tools.py** with both tests. The first checks what the kernel offers a caller. The second seeds two tasks *after registration* and calls the registered function by name. That order will catch a tool that kept an old snapshot of the list.

```python
import unittest

from semantic_kernel import Kernel

from task_tools import register_tools
from tasks import TaskList


class RegisteredToolTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = TaskList()
        self.kernel = Kernel()
        register_tools(self.kernel, self.tasks)

    def test_only_list_tasks_is_available(self):
        self.assertIn("Tasks", self.kernel.plugins)
        plugin = self.kernel.plugins["Tasks"]
        self.assertEqual(list(plugin.functions), ["ListTasks"])
        metadata = plugin["ListTasks"].metadata
        self.assertEqual(metadata.name, "ListTasks")
        self.assertEqual(metadata.description, "List the current tasks in numbered order.")
        self.assertEqual(metadata.parameters, [])

    async def test_call_sees_the_current_list(self):
        self.tasks.add("Book the train")
        self.tasks.add("Call Sam")
        result = await self.kernel.invoke(plugin_name="Tasks", function_name="ListTasks")
        self.assertEqual(result.value, "1. Book the train\n2. Call Sam")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Call Sam"])
```

Create **task_tools.py** beside the tests. The decorator gives the Python method its public name and description. Leave the registration function empty for this first run.

```python
from semantic_kernel.functions import kernel_function

from tasks import TaskList


class TaskTools:
    def __init__(self, tasks: TaskList):
        self.tasks = tasks

    @kernel_function(name="ListTasks", description="List the current tasks in numbered order.")
    def list_tasks(self) -> str:
        titles = self.tasks.list_tasks()
        if not titles:
            return "No tasks yet!"
        return "\n".join(f"{number}. {title}" for number, title in enumerate(titles, 1))


def register_tools(kernel, tasks):
    pass
```

Predict what happens: Python can import the decorated method. Is that enough for this particular kernel to find it?

```sh
uv run --no-sync python -m unittest -v test_task_tools.RegisteredToolTests.test_only_list_tasks_is_available
```

Expect one failure at `self.assertIn("Tasks", self.kernel.plugins)`. The kernel has no entry for Tasks. An import error is a different problem: check that you created both files and ran the command with uv from the practice folder.

## Register the plugin and call it

Replace **task_tools.py** with the following version. Only the last line changes. It hands the kernel a plugin instance connected to your existing task list.

```python
from semantic_kernel.functions import kernel_function

from tasks import TaskList


class TaskTools:
    def __init__(self, tasks: TaskList):
        self.tasks = tasks

    @kernel_function(name="ListTasks", description="List the current tasks in numbered order.")
    def list_tasks(self) -> str:
        titles = self.tasks.list_tasks()
        if not titles:
            return "No tasks yet!"
        return "\n".join(f"{number}. {title}" for number, title in enumerate(titles, 1))


def register_tools(kernel, tasks):
    kernel.add_plugin(TaskTools(tasks), plugin_name="Tasks")
```

```sh
uv run --no-sync python -m unittest -v
```

Expect **seven tests, all passing**. The second tool test goes through the kernel’s registry. The returned object's `value` holds the Python string. Here the call returns two numbered lines, and the list still contains the original titles.

## See the tool for yourself

Open the interpreter in the same folder:

```sh
uv run --no-sync python -m asyncio
```

Enter these lines at the Python prompt. This interpreter lets you use `await` directly.

```pycon
>>> from semantic_kernel import Kernel
>>> from tasks import TaskList
>>> from task_tools import register_tools
>>> tasks = TaskList()
>>> kernel = Kernel()
>>> register_tools(kernel, tasks)
>>> info = kernel.plugins["Tasks"]["ListTasks"].metadata
>>> print(info.name, info.description, info.parameters, sep=" | ")
ListTasks | List the current tasks in numbered order. | []
>>> tasks.add("Book the train")
>>> tasks.add("Call Sam")
>>> result = await kernel.invoke(plugin_name="Tasks", function_name="ListTasks")
>>> print(result.value)
1. Book the train
2. Call Sam
>>> exit()
```

The empty brackets mean the caller supplies no tool arguments. The titles live in the TaskList instance. The test and this prompt both chose the tool by name; there has been no model decision yet.

## Checkpoint and recovery

The [worked checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/3fc19f202e1e31de238de36917c8fb64a9900ef4/course/checkpoints/02) contains six files. If your tests differ, compare the plugin name, tool name and registration line first. To recover without overwriting your edits, open a new Bash terminal in a parent directory, choose an unused folder name and run:

```sh
(
  set -e
  mkdir one-tool-recovery
  cd one-tool-recovery
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/3fc19f202e1e31de238de36917c8fb64a9900ef4/course/checkpoints/02
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py pyproject.toml uv.lock; do
    curl -fsSLO "$checkpoint/$file"
  done
  uv sync --locked --python 3.12
  uv run --no-sync python -m unittest -v
)
```

Check that all seven tests ran. If curl reports a failed download, fetch the missing file before continuing.

**Try it.** Start a fresh asyncio prompt and repeat the example without the two `tasks.add` lines. Predict the returned text, then run the call. You should see `No tasks yet!`. Close the prompt to discard the experiment; your seven-test starting point stays intact.

**Next.** [Chapter 3 · Follow one tool call](03-follow-one-tool-call.md) will supply a scripted request for ListTasks. You’ll trace it from the request to the registered function and back to the conversation.

[Back to the course map](../README.md)
