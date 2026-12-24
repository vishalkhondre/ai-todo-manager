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
