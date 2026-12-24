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
