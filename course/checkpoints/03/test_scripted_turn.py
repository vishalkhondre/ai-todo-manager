import unittest
from unittest.mock import patch

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatHistory, FunctionCallContent, FunctionResultContent

from scripted_turn import run_turn
from task_tools import register_tools
from tasks import TaskList


class ScriptedTurnTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.kernel = Kernel()
        self.tasks = TaskList()
        register_tools(self.kernel, self.tasks)
        self.call = FunctionCallContent(id="request-42", name="Tasks-ListTasks", arguments="{}")

    async def test_call_runs_once(self):
        with patch.object(Kernel, "invoke", autospec=True, side_effect=Kernel.invoke) as invoke:
            history = await run_turn(self.kernel, "List my tasks", self.call)
            invoke.assert_awaited_once()
        self.assertIsInstance(history, ChatHistory)
        self.assertEqual([m.role.value for m in history.messages], ["user", "assistant", "tool", "assistant"])
        self.assertEqual(history[0].content, "List my tasks")
        request = history[1].items[0]
        reply = history[2].items[0]
        self.assertIsInstance(request, FunctionCallContent)
        self.assertEqual(request.arguments, "{}")
        self.assertIsInstance(reply, FunctionResultContent)
        self.assertEqual((request.name, request.id), ("Tasks-ListTasks", "request-42"))
        self.assertEqual(reply.id, request.id)
        self.assertEqual(reply.result, "No tasks yet!")

    async def test_answer_uses_current_tool_result(self):
        for title in ("Book the train", "Collect the parcel"):
            self.tasks.add(title)
            history = await run_turn(self.kernel, "List my tasks", self.call)
            expected = "\n".join(f"{i}. {t}" for i, t in enumerate(self.tasks.list_tasks(), 1))
            self.assertEqual(history[2].items[0].result, expected)
            self.assertEqual(history[3].content, f"Your tasks:\n{expected}")
