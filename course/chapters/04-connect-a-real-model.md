# Chapter 4 · Connect a real model

**Build Your First AI Agent, Test-First · 4 of 6 · about 45 minutes (estimate)**

In chapter 3 you wrote the assistant’s tool request by hand. Now ask two versions of the same question. Can the model choose the task tool both times and tell you exactly what it returned?

You can finish this chapter without an Azure account or an API key. You’ll run the real task tool and supply the model’s two replies in a test. The optional Azure exercise lets you ask a deployed model the same questions from your own terminal.

## Start with nine passing tests

**Continuing from chapter 3?** Open your original nine-test practice folder in Bash. Keep optional experiments in their separate copy and skip the download below.

**Joining here?** Use Bash on Linux, macOS or Windows with WSL, Python 3.12, curl and uv. From a parent directory, run this block to download the eight chapter 3 files into a new folder. If that name exists, choose an unused name in all three places.

```sh
(
  set -e
  mkdir live-model-practice
  cd live-model-practice
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/fb0fd0567584a04e52ae2a2410b0c45117b21d3d/course/checkpoints/03
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py scripted_turn.py test_scripted_turn.py pyproject.toml uv.lock; do
    curl -fsSLO "$checkpoint/$file"
  done
) && cd live-model-practice
```

From either starting point, run the baseline. The first installation needs internet access. The lockfile and Semantic Kernel version stay the same as in chapter 3.

```sh
uv sync --locked --python 3.12 &&
uv run --no-sync python -m unittest -v
```

Expect nine passes. Resolve any download, import or baseline failure before adding the live turn.

## Decide what counts as a successful turn

Seed the list with “Book the train” and “Collect the parcel”. Ask “What's on my task list?” and “Remind me what I still need to do.” Give each question its own history so the second can’t borrow the answer from the first.

For each question the assistant must request `Tasks-ListTasks` once, supply an empty JSON object, and include a call ID. Your program will run the real tool, return its result to Azure under that ID, then ask for the final assistant message. For this exercise the user should receive the exact numbered list, including order and duplicates. This makes a plausible stale answer easy to catch.

## Write the offline tests first

Create **test_live_turn.py** with the following tests. `AsyncMock` supplies replies at the chat-service boundary. Both the kernel and the registered task tool are real.

```python
import unittest
from unittest.mock import AsyncMock, patch

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatMessageContent, FunctionCallContent
from semantic_kernel.contents.utils.author_role import AuthorRole

from live_turn import PROMPTS, TITLES, TurnError, ask
from task_tools import register_tools
from tasks import TaskList


def message(text=None, items=None):
    return ChatMessageContent(role=AuthorRole.ASSISTANT, content=text, items=items or [])


def requested(name="Tasks-ListTasks", arguments="{}"):
    return message(items=[FunctionCallContent(id="call-4", name=name, arguments=arguments)])


class LiveTurnTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.kernel = Kernel()
        tasks = TaskList()
        for title in TITLES:
            tasks.add(title)
        register_tools(self.kernel, tasks)
        self.service = AsyncMock()

    async def test_two_phrasings_use_the_tool(self):
        for prompt in PROMPTS:
            with self.subTest(prompt=prompt):
                text = "1. Book the train\n2. Collect the parcel"
                send = self.service.get_chat_message_content
                send.reset_mock()
                send.side_effect = [requested(), message(text)]
                with patch.object(Kernel, "invoke", autospec=True, side_effect=Kernel.invoke) as invoke:
                    call, answer = await ask(self.service, self.kernel, prompt)
                    invoke.assert_awaited_once_with(self.kernel, plugin_name="Tasks", function_name="ListTasks")
                self.assertEqual((call.name, call.arguments, answer), ("Tasks-ListTasks", "{}", text))
                self.assertEqual(send.await_count, 2)
                history = send.await_args.args[0]
                self.assertEqual(history[1].content, prompt)
                result = history[-1].items[0]
                self.assertEqual(result.id, call.id)
                self.assertEqual(result.result, "1. Book the train\n2. Collect the parcel")

    async def test_unusable_requests_stop_before_dispatch(self):
        first_responses = [
            message("Already done"), requested("Tasks-RemoveTask"), requested(arguments='{"number":1}'),
            message(items=requested().items + requested().items),
        ]
        for response in first_responses:
            with self.subTest(response=response):
                self.service.get_chat_message_content.return_value = response
                with patch.object(Kernel, "invoke", autospec=True) as invoke:
                    with self.assertRaises(TurnError):
                        await ask(self.service, self.kernel, PROMPTS[0])
                    invoke.assert_not_awaited()

    async def test_incomplete_final_answer_fails(self):
        self.service.get_chat_message_content.side_effect = [requested(), message(TITLES[0])]
        with self.assertRaisesRegex(TurnError, "reproduce the tool result"):
            await ask(self.service, self.kernel, PROMPTS[0])

    async def test_wrong_tool_result_stops_before_final_answer(self):
        empty_kernel = Kernel()
        register_tools(empty_kernel, TaskList())
        send = self.service.get_chat_message_content
        send.side_effect = [requested(), message(" and ".join(TITLES))]
        with self.assertRaisesRegex(TurnError, "match the saved tasks"):
            await ask(self.service, empty_kernel, PROMPTS[0], expected_titles=TITLES)
        self.assertEqual(send.await_count, 1)

    async def test_changed_list_rejects_a_stale_answer(self):
        kernel = Kernel()
        tasks = TaskList()
        tasks.add("Return a library book")
        register_tools(kernel, tasks)
        send = self.service.get_chat_message_content
        send.side_effect = [requested(), message("1. Book the train\n2. Collect the parcel")]
        with self.assertRaisesRegex(TurnError, "reproduce the tool result"):
            await ask(self.service, kernel, PROMPTS[0])
        send.side_effect = [requested(), message("1. Return a library book")]
        _, answer = await ask(self.service, kernel, PROMPTS[1])
        self.assertEqual(answer, "1. Return a library book")
```

The first test uses both questions. Its spy forwards each call to the real kernel and counts exactly one dispatch. The other tests reject unusable requests, a partial answer, a tool result from the wrong list and a stale answer after the task list changes. None of these tests contacts a provider.

Create **live_turn.py** with this deliberately incomplete implementation. It accepts the call and returns an answer immediately.

```python
PROMPTS = ("What's on my task list?", "Remind me what I still need to do.")
TITLES = ("Book the train", "Collect the parcel")


class TurnError(Exception):
    pass


async def ask(service, kernel, prompt, expected_titles=None):
    return None, "No tool was called."
```

```sh
uv run --no-sync python -m unittest -v test_live_turn.LiveTurnTests.test_two_phrasings_use_the_tool
```

Expect one test with two failing subtests. Look for an assertion that the kernel should have been awaited once. It was awaited zero times for both questions. An import error means the test never reached that check.

## Let the model choose and keep control of execution

Replace all of **live_turn.py** with this file.

```python
import asyncio
import json
import logging
import os

from semantic_kernel import Kernel
from semantic_kernel.connectors.ai import FunctionChoiceBehavior
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion, AzureChatPromptExecutionSettings
from semantic_kernel.contents import ChatHistory, FunctionCallContent, FunctionResultContent

from task_tools import register_tools
from tasks import TaskList

TITLES = ("Book the train", "Collect the parcel")
PROMPTS = ("What's on my task list?", "Remind me what I still need to do.")


class TurnError(Exception):
    """An observable requirement for this turn was not met."""


def make_service():
    names = ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT_NAME", "AZURE_OPENAI_API_KEY")
    deployment = os.getenv(names[1]) or os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME")
    values = (os.getenv(names[0]), deployment, os.getenv(names[2]))
    missing = [name for name, value in zip(names, values) if not value]
    if missing:
        raise TurnError("Set these environment variables: " + ", ".join(missing))
    return AzureChatCompletion(
        endpoint=os.environ[names[0]],
        deployment_name=deployment,
        api_key=os.environ[names[2]],
        api_version=os.getenv("AZURE_OPENAI_API_VERSION"),
    )


async def ask(service, kernel, prompt, expected_titles=None):
    history = ChatHistory()
    history.add_system_message("To answer questions about tasks, look up the current list. Return the tool’s complete text exactly, including numbering and line breaks.")
    history.add_user_message(prompt)
    settings = AzureChatPromptExecutionSettings(
        function_choice_behavior=FunctionChoiceBehavior.Auto(auto_invoke=False)
    )
    request = await service.get_chat_message_content(history, settings=settings, kernel=kernel)
    calls = [item for item in request.items if isinstance(item, FunctionCallContent)] if request else []
    if len(calls) != 1:
        raise TurnError("Expected exactly one tool request.")
    call = calls[0]
    if call.name != "Tasks-ListTasks" or not call.id:
        raise TurnError("Expected Tasks-ListTasks with a call ID.")
    try:
        arguments = json.loads(call.arguments) if isinstance(call.arguments, str) else call.arguments
    except ValueError:
        raise TurnError("Tool arguments must be a JSON object.") from None
    if arguments != {}:
        raise TurnError("ListTasks requires empty arguments.")
    history.add_message(request)
    result = await kernel.invoke(plugin_name=call.plugin_name, function_name=call.function_name)
    if expected_titles is not None:
        expected = "\n".join(f"{n}. {title}" for n, title in enumerate(expected_titles, 1)) or "No tasks yet!"
        if result.value != expected:
            raise TurnError("The tool result does not match the saved tasks.")
    reply = FunctionResultContent.from_function_call_content_and_result(call, result)
    history.add_message(reply.to_chat_message_content())

    final = await service.get_chat_message_content(
        history, settings=AzureChatPromptExecutionSettings(), kernel=kernel
    )
    if not final or any(isinstance(item, FunctionCallContent) for item in final.items):
        raise TurnError("Expected a final answer after the tool returned.")
    answer = final.content or ""
    if answer.strip() != reply.result:
        raise TurnError("The final answer must reproduce the tool result.")
    return call, answer


async def main():
    service = make_service()
    kernel = Kernel()
    tasks = TaskList()
    for title in TITLES:
        tasks.add(title)
    register_tools(kernel, tasks)
    for prompt in PROMPTS:
        call, answer = await ask(service, kernel, prompt, expected_titles=TITLES)
        print(f"User: {prompt}\nTool: {call.name} {{}} (1 call)\nAssistant: {answer}")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(main())
    except TurnError as error:
        raise SystemExit(str(error)) from None
    except Exception:
        raise SystemExit("Azure request failed. Check endpoint, deployment, key, API version and network.") from None
```

`Auto(auto_invoke=False)` offers the registered tool to the model. The model chooses whether to request it. Your code inspects the request before dispatch and declines unexpected names, arguments or additional calls. The second completion receives the tool result in the history. It uses settings that omit the tools because the only remaining job is to answer.

The demo supplies its known seed titles as a separate check on what came back from the real tool. The final comparison uses the actual tool output. A different caller can give `ask` its own kernel and task list.

```sh
uv run --no-sync python -m unittest -v
```

Expect **14 passing tests**. That confirms how your program responds to the supplied messages. A live run checks whether your actual deployment chooses the tool.

## Read the offline replay

Here is a recorded run of `main()` with the two model replies for each question supplied by the test fixture. The kernel ran `ListTasks` against the saved list; the final assistant text came from the fixture. No prompt went to Azure.

```text
User: What's on my task list?
Tool: Tasks-ListTasks {} (1 call)
Assistant: 1. Book the train
2. Collect the parcel
User: Remind me what I still need to do.
Tool: Tasks-ListTasks {} (1 call)
Assistant: 1. Book the train
2. Collect the parcel
```

## Optional exercise · Run both prompts against Azure

The published checkpoint passed all 14 offline tests. The course has no recorded live Azure response. If you’re following along without Azure, skip to [Checkpoint and recovery](#checkpoint-and-recovery).

A successful live run sends four chat requests and may incur Azure charges. Use a deployment you have permission to use. Keep the key in your local terminal and out of source files, commits and logs.

Use the resource endpoint supplied by your Azure administrator, typically `https://YOUR-RESOURCE.openai.azure.com/`, the **deployment name** shown in Azure, and an API key for that resource. The deployment name can differ from the base model name. Use a deployment that supports chat completions with tools. For setup details, see [Azure OpenAI function calling](https://learn.microsoft.com/en-us/azure/ai-services/openai/how-to/function-calling).

If those settings are already exported in this Bash terminal, skip the next block. Otherwise enter them when prompted. The key prompt hides what you type. The alternate deployment variable `AZURE_OPENAI_CHAT_DEPLOYMENT_NAME` is also accepted.

```sh
read -r -p "Azure OpenAI HTTPS endpoint: " AZURE_OPENAI_ENDPOINT
read -r -p "Azure deployment name: " AZURE_OPENAI_DEPLOYMENT_NAME
read -r -s -p "Azure OpenAI API key: " AZURE_OPENAI_API_KEY
printf '\n'
export AZURE_OPENAI_ENDPOINT AZURE_OPENAI_DEPLOYMENT_NAME AZURE_OPENAI_API_KEY
```

If your deployment requires a particular API version, export it as `AZURE_OPENAI_API_VERSION`; otherwise the pinned SDK uses its default. Run the live command from the practice folder.

```sh
uv run --no-sync python live_turn.py
```

For **each** question, look for a tool line reading `Tool: Tasks-ListTasks {} (1 call)` followed by an assistant answer with both numbered titles. The script prints that trace only after the real request, dispatch and final-answer checks succeed. If the first prompt passes and the second fails, the process still exits unsuccessfully.

If an environment variable is missing, the command names it. If Azure rejects the request, check the endpoint, deployment name, credentials, API version and network without printing your key. A message about the number of calls, arguments or answer means the model returned something the exercise can’t accept. Inspect which check failed before retrying; another live run may incur charges.

## Checkpoint and recovery

Compare the two new files with the [worked chapter 4 checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/f0e8eef05e77248aa3c07727352ce33346812d03/course/checkpoints/04). To recover in a separate folder, open a terminal in a parent directory. Use an unused recovery name. This block runs the offline suite.

```sh
(
  set -e
  mkdir live-model-recovery
  cd live-model-recovery
  checkpoint=https://raw.githubusercontent.com/vishalkhondre/ai-todo-manager/f0e8eef05e77248aa3c07727352ce33346812d03/course/checkpoints/04
  for file in tasks.py test_tasks.py task_tools.py test_task_tools.py scripted_turn.py test_scripted_turn.py live_turn.py test_live_turn.py pyproject.toml uv.lock; do
    curl -fsSLO "$checkpoint/$file"
  done
  uv sync --locked --python 3.12
  uv run --no-sync python -m unittest -v
)
```

Expect 14 passes. The subshell leaves you in the parent directory. To continue in the recovered copy, run `cd live-model-recovery`.

## Try it

In a separate copy, change the alternative title in `test_changed_list_rejects_a_stale_answer` and its expected answer. Run that test alone. The stale answer should still be rejected, and the new answer should still pass. This experiment uses the local kernel and sends no live requests. Keep the original 14-test folder for chapter 5.

**Next.** The assistant can read the list. In [chapter 5](05-let-it-change-the-list.md), you’ll add and remove tasks.

[Back to the course map](../README.md)
