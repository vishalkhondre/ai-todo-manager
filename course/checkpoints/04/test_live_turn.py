import unittest
from unittest.mock import AsyncMock, patch

from semantic_kernel import Kernel
from semantic_kernel.contents import ChatMessageContent, FunctionCallContent
from semantic_kernel.contents.utils.author_role import AuthorRole

from live_turn import PROMPTS, TITLES, TurnError, ask
from task_tools import register_tools
from tasks import TaskList


def message(text=None, items=None):
    return ChatMessageContent(role=AuthorRole.ASSISTANT, content=text, items=items or [])


def requested(name="Tasks-ListTasks", arguments="{}"):
    return message(items=[FunctionCallContent(id="call-4", name=name, arguments=arguments)])


class LiveTurnTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.kernel = Kernel()
        tasks = TaskList()
        for title in TITLES:
            tasks.add(title)
        register_tools(self.kernel, tasks)
        self.service = AsyncMock()

    async def test_two_phrasings_use_the_tool(self):
        for prompt in PROMPTS:
            with self.subTest(prompt=prompt):
                text = "1. Book the train\n2. Collect the parcel"
                send = self.service.get_chat_message_content
                send.reset_mock()
                send.side_effect = [requested(), message(text)]
                with patch.object(Kernel, "invoke", autospec=True, side_effect=Kernel.invoke) as invoke:
                    call, answer = await ask(self.service, self.kernel, prompt)
                    invoke.assert_awaited_once_with(self.kernel, plugin_name="Tasks", function_name="ListTasks")
                self.assertEqual((call.name, call.arguments, answer), ("Tasks-ListTasks", "{}", text))
                self.assertEqual(send.await_count, 2)
                history = send.await_args.args[0]
                self.assertEqual(history[1].content, prompt)
                result = history[-1].items[0]
                self.assertEqual(result.id, call.id)
                self.assertEqual(result.result, "1. Book the train\n2. Collect the parcel")

    async def test_unusable_requests_stop_before_dispatch(self):
        first_responses = [
            message("Already done"), requested("Tasks-RemoveTask"), requested(arguments='{"number":1}'),
            message(items=requested().items + requested().items),
        ]
        for response in first_responses:
            with self.subTest(response=response):
                self.service.get_chat_message_content.return_value = response
                with patch.object(Kernel, "invoke", autospec=True) as invoke:
                    with self.assertRaises(TurnError):
                        await ask(self.service, self.kernel, PROMPTS[0])
                    invoke.assert_not_awaited()

    async def test_incomplete_final_answer_fails(self):
        self.service.get_chat_message_content.side_effect = [requested(), message(TITLES[0])]
        with self.assertRaisesRegex(TurnError, "reproduce the tool result"):
            await ask(self.service, self.kernel, PROMPTS[0])

    async def test_wrong_tool_result_stops_before_final_answer(self):
        empty_kernel = Kernel()
        register_tools(empty_kernel, TaskList())
        send = self.service.get_chat_message_content
        send.side_effect = [requested(), message(" and ".join(TITLES))]
        with self.assertRaisesRegex(TurnError, "match the saved tasks"):
            await ask(self.service, empty_kernel, PROMPTS[0], expected_titles=TITLES)
        self.assertEqual(send.await_count, 1)

    async def test_changed_list_rejects_a_stale_answer(self):
        kernel = Kernel()
        tasks = TaskList()
        tasks.add("Return a library book")
        register_tools(kernel, tasks)
        send = self.service.get_chat_message_content
        send.side_effect = [requested(), message("1. Book the train\n2. Collect the parcel")]
        with self.assertRaisesRegex(TurnError, "reproduce the tool result"):
            await ask(self.service, kernel, PROMPTS[0])
        send.side_effect = [requested(), message("1. Return a library book")]
        _, answer = await ask(self.service, kernel, PROMPTS[1])
        self.assertEqual(answer, "1. Return a library book")
