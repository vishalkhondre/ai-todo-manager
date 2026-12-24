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
