# Final course review · 24 December 2026

The same learner and critical reviewer who checked the individual chapters returned for the full course. Both were agents. The learner started in an empty folder and carried the code from each rendered chapter into the next. Separately, the reviewer rebuilt the checkpoints from the lesson code, checked the intended failures and compared the results with the brief.

| Chapter | Tests passing at the end | What the replay showed |
| --- | ---: | --- |
| 1. Build the task list | 5 | Adding, listing a copy, numbered removal and invalid positions. |
| 2. Give the agent one tool | 7 | The registered read tool took no arguments and returned the seeded tasks in order. |
| 3. Follow one tool call | 9 | One scripted request invoked the real tool once and returned the result under the same call ID. |
| 4. Connect a real model | 14 | Both phrasings worked with scripted replies. The installed Azure connector sent the expected request and result through a local HTTP fixture, then requested its final answer with no tools offered. |
| 5. Let it change the list | 21 | An ambiguous removal preserved both tasks. Using the full title removed only the selected task. |
| 6. Catch a false success | 24 | The state assertion caught a missing write and a repeated write. A terminal session shared one list across show, add and remove. |

## What changed

- Chapter 1 now tells Windows learners when to start in WSL. Chapter 2 stops dependency setup if either lock or project download fails.
- The landing page explains that readers can complete the course without an Azure account. Chapter 4 shows a captured offline conversation for both prompts and states which replies came from the test fixture.
- The original demos started with separate task lists. The final chapter now brings both plugins into a single interactive command loop. The command picks the tool locally. The optional live model in chapter 4 has access to the reading tool only.
- The final checkpoint contains the terminal and its tests. All 17 files recovered from the fixed commit matched the learner’s final folder. A temporary GitHub download limit interrupted recovery after 15 files. Retrying the remaining files succeeded. The lesson now includes retries and instructions for resuming.
- The hosted full-course replay installs the locked dependencies, then runs all six chapter checks with an empty environment and no network connection. The site check also validates the destinations of local links and page anchors.

## Coverage

Linux, Python 3.12.16 and Semantic Kernel 1.48.0 were tested locally. Dependency installation and checkpoint downloads used the internet. No Azure credential or live model call was used. The Azure service’s real tool choice remains unverified. The learner recreated a temporary virtual environment during chapter 2 after scratch storage filled; the source stayed in the same folder. Windows/WSL, macOS, screen-reader use and human reading time were not tested in this review.

[Full-course replay runs](https://github.com/vishalkhondre/ai-todo-manager/actions/workflows/replay-course.yml?query=branch%3Acourse%2Ffinal-review) · [Final checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/0c74bc73274151f02199196bcb4b2813455edaa5/course/checkpoints/06) · [Course on GitHub Pages](https://vishalkhondre.github.io/ai-todo-manager/)
