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
