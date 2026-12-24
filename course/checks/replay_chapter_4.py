"""Replay chapter 4 locally using the locked SDK and an in-memory HTTP transport."""
from importlib.metadata import version
from pathlib import Path
import re
import shutil
import sys
import tempfile

from replay_chapter_2 import COURSE, execute, run_tests
from replay_chapter_3 import checkpoint_files


# Exercise the Azure connector, its OpenAI client and the actual registered plugin.
# HTTPX intercepts the request after the client has built its final URL and body.
WIRE_CHECK = """
import asyncio, json, os
from unittest.mock import patch
import httpx2 as httpx
from semantic_kernel import Kernel
from live_turn import make_service, ask
from task_tools import register_tools
from tasks import TaskList

for key in list(os.environ):
    if key.upper() in {'ALL_PROXY', 'HTTPS_PROXY', 'HTTP_PROXY'}:
        del os.environ[key]
os.environ.update(AZURE_OPENAI_ENDPOINT='https://course-review.openai.azure.com',
                  AZURE_OPENAI_DEPLOYMENT_NAME='review-deployment',
                  AZURE_OPENAI_API_VERSION='2024-10-21',
                  AZURE_OPENAI_API_KEY='offline-fixture')
requests = []
async def respond(self, request):
    assert request.url.host == 'course-review.openai.azure.com', request.url
    assert request.url.path == '/openai/deployments/review-deployment/chat/completions', request.url
    assert request.url.params['api-version'] == '2024-10-21'
    assert request.headers['api-key'] == 'offline-fixture'
    body = json.loads(request.content)
    requests.append(body)
    if len(requests) == 1:
        assert [t['function']['name'] for t in body['tools']] == ['Tasks-ListTasks']
        assert body.get('tool_choice') == 'auto', body.get('tool_choice')
        message = dict(role='assistant', content=None, tool_calls=[dict(id='review-42', type='function',
            function=dict(name='Tasks-ListTasks', arguments='{}'))])
        finish = 'tool_calls'
    else:
        assert len(requests) == 2
        assert not body.get('tools') and body.get('tool_choice') in (None, 'none'), body
        tool = next(m for m in body['messages'] if m['role'] == 'tool')
        assert tool['tool_call_id'] == 'review-42' and 'Read the agenda' in tool['content'], tool
        message = dict(role='assistant', content='1. Read the agenda')
        finish = 'stop'
    return httpx.Response(200, json=dict(id='chatcmpl-review', object='chat.completion', created=1,
        model='review-deployment', choices=[dict(index=0, message=message, finish_reason=finish)]))
class CountingList(TaskList):
    reads = 0
    def list_tasks(self):
        self.reads += 1
        return super().list_tasks()
async def test():
    kernel, tasks = Kernel(), CountingList()
    tasks.add('Read the agenda')
    register_tools(kernel, tasks)
    with patch.object(httpx.AsyncHTTPTransport, 'handle_async_request', respond):
        call, answer = await ask(make_service(), kernel, 'What is on my list?')
    assert len(requests) == 2 and tasks.reads == 1
    assert answer == '1. Read the agenda'
asyncio.run(test())
"""


OFFLINE_DEMO = r"""
import asyncio
from unittest.mock import AsyncMock, patch
from live_turn import main, PROMPTS
from test_live_turn import requested, message

service = AsyncMock()
answers = []
for prompt in PROMPTS:
    answers.extend([requested(), message("1. Book the train\n2. Collect the parcel")])
service.get_chat_message_content.side_effect = answers
with patch("live_turn.make_service", return_value=service):
    asyncio.run(main())
"""


def replay(root):
    lesson, = (COURSE / "chapters").glob("04-*.md")
    text = lesson.read_text()
    blocks = re.findall(r"^```python\n(.*?)^```$", text, re.S | re.M)
    if len(blocks) != 3:
        raise ValueError("Expected three Python blocks")
    folder = root / "practice"
    folder.mkdir()
    start, end = COURSE / "checkpoints/03", COURSE / "checkpoints/04"
    for name in checkpoint_files(start):
        shutil.copyfile(start / name, folder / name)
    run_tests(folder, 0, "Ran 9 tests", "OK")
    (folder / "test_live_turn.py").write_text(blocks[0])
    module = folder / "live_turn.py"
    module.write_text(blocks[1])
    target = "test_live_turn.LiveTurnTests.test_two_phrasings_use_the_tool"
    if "python -m unittest -v " + target not in text:
        raise ValueError("The chapter's red test command changed")
    run_tests(folder, 1, "Ran 1 test", "Awaited 0 times", "FAILED (failures=2)", target=target)
    module.write_text(blocks[2])
    run_tests(folder, 0, "Ran 14 tests", "OK")
    status, output = execute(folder, "runpy.run_module('live_turn', run_name='__main__')")
    if status == 0 or "AZURE_OPENAI_ENDPOINT" not in output or "Assistant:" in output:
        raise RuntimeError(f"Unconfigured live run did not fail clearly: {output}")
    status, output = execute(folder, OFFLINE_DEMO)
    traces = re.findall(r"^```text\n(.*?)^```$", text, re.S | re.M)
    if status or traces != [output]:
        raise ValueError("The offline conversation differs from the recorded trace.")
    status, output = execute(folder, WIRE_CHECK)
    if status:
        raise RuntimeError(output)
    print("Verified Azure request URL, version, deployment, tool schema, dispatch and reply without a network call")
    if checkpoint_files(folder) != checkpoint_files(end):
        raise ValueError("Page-built files differ from checkpoint")
    for name in checkpoint_files(end):
        if (folder / name).read_bytes() != (end / name).read_bytes():
            raise ValueError(f"Page-built {name} differs from checkpoint")


if __name__ == "__main__":
    if sys.version_info[:2] != (3, 12) or version("semantic-kernel") != "1.48.0":
        raise SystemExit("Use the locked chapter environment")
    with tempfile.TemporaryDirectory() as root:
        replay(Path(root))
