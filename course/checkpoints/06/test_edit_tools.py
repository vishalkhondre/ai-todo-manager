import unittest

from semantic_kernel import Kernel
from semantic_kernel.functions import KernelArguments

from edit_tools import register_edits
from tasks import TaskList


class EditTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tasks = TaskList()
        self.kernel = Kernel()
        register_edits(self.kernel, self.tasks)

    async def call(self, name, **values):
        result = await self.kernel.invoke(
            plugin_name="Edits", function_name=name, arguments=KernelArguments(**values)
        )
        return result.value

    def test_write_tools_are_registered(self):
        self.assertIn("Edits", self.kernel.plugins)
        self.assertEqual(set(self.kernel.plugins["Edits"].functions), {"AddTask", "RemoveTask"})

    async def test_add_saves_the_title(self):
        self.assertEqual(await self.call("AddTask", title="  Book the train  "), "Added: Book the train")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train"])

    async def test_ambiguous_then_clarified(self):
        titles = ["Book the train", "Call Sam", "Check train times"]
        for title in titles:
            self.tasks.add(title)
        answer = await self.call("RemoveTask", query="train")
        self.assertEqual(answer, "Which task? Give its full title:\nBook the train\nCheck train times")
        self.assertEqual(self.tasks.list_tasks(), titles)
        self.assertEqual(await self.call("RemoveTask", query=" CHECK TRAIN TIMES "), "Removed: Check train times")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Call Sam"])
        self.tasks.add("  Pack the bags  ")
        await self.call("RemoveTask", query="Pack the bags")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Call Sam"])

    async def test_blank_inputs_leave_the_list_alone(self):
        self.tasks.add("Call Sam")
        self.assertEqual(await self.call("AddTask", title="  "), "Give the task a title.")
        self.assertEqual(await self.call("RemoveTask", query=" "), "Give me a title to look for.")
        self.assertEqual(self.tasks.list_tasks(), ["Call Sam"])

    async def test_unknown_title(self):
        self.tasks.add("Call Sam")
        self.assertEqual(await self.call("RemoveTask", query="train"), "No matching task.")
        self.assertEqual(self.tasks.list_tasks(), ["Call Sam"])

    async def test_duplicate_exact_title(self):
        self.tasks.add("Book the train")
        self.tasks.add("Book the train")
        self.assertIn("can't tell them apart", await self.call("RemoveTask", query="Book the train"))
        self.assertEqual(self.tasks.list_tasks(), ["Book the train", "Book the train"])

    async def test_single_partial_title_needs_confirmation(self):
        self.tasks.add("Book the train")
        self.assertEqual(await self.call("RemoveTask", query="train"), "Which task? Give its full title:\nBook the train")
        self.assertEqual(self.tasks.list_tasks(), ["Book the train"])
