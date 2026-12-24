import unittest

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory

from edit_tools import register_edits
from task_tools import register_tools
from tasks import TaskList
from terminal import HELP, handle_command


class TerminalTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = TaskList()
        self.kernel = Kernel()
        register_tools(self.kernel, self.tasks)
        register_edits(self.kernel, self.tasks)
        self.history = ChatHistory()

    async def enter(self, line):
        return await handle_command(self.kernel, self.history, line)

    async def test_commands_share_one_list(self):
        await self.enter("add Book the train")
        await self.enter("add Check train times")
        self.assertEqual(await self.enter("show"), "1. Book the train\n2. Check train times")

        self.assertIn("Which task?", await self.enter("remove train"))
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Check train times"])
        await self.enter("remove Check train times")
        self.assertEqual(await self.enter("show"), "1. Book the train")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train"])

    async def test_incomplete_command_preserves_tasks(self):
        self.tasks.add("Buy milk")
        self.assertEqual(await self.enter("remove"), HELP)
        self.assertEqual(self.tasks.list_tasks(), ["Buy milk"])
