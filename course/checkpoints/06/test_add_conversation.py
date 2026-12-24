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
