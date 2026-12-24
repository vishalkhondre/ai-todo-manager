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
