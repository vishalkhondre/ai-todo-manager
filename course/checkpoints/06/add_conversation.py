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
