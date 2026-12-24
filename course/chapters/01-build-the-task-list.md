# Chapter 1 · Build the task list

**Build Your First AI Agent, Test-First · 1 of 6 · about 30 minutes (estimate)**

Before an assistant can remove a task, the list needs a reliable way to remove one entry. You’ll build that operation and test what happens to the remaining tasks.

A task list shows **1. Buy bread** and **2. Call Sam**. You finish buying bread and remove number 1. Which number should “Call Sam” have now? We’ll build the part of the program that answers that question. Later code can use it without knowing how Python stores the tasks.

You’ll need a text editor, a terminal and Python 3.12. Once Python is installed, the exercise works offline using its built-in test runner. On Windows, start in a WSL Bash terminal with Python 3.12 installed there if you plan to follow the whole course. For this chapter alone, you can also use native Windows and replace `python3.12` with `py -3.12`.

## Start with an empty folder

Run these commands from a directory where `task-list-practice` doesn’t exist. If you already have a folder by that name, choose a new name. Keep both Python files together and run all tests from inside this folder.

```sh
python3.12 --version
mkdir task-list-practice
cd task-list-practice
```

## Add a task and read the list

Write the test first. Create **test_tasks.py** with this entire block.

```python
import unittest

from tasks import TaskList


class TaskListTests(unittest.TestCase):
    def test_add_then_list_in_order(self):
        tasks = TaskList()
        tasks.add("Buy bread")
        tasks.add("Call Sam")
        self.assertEqual(tasks.list_tasks(), ["Buy bread", "Call Sam"])
```

Create **tasks.py** with this starting interface. The two methods let the test reach its assertion before we decide how to store anything.

```python
class TaskList:
    def add(self, title):
        pass

    def list_tasks(self):
        return []
```

```sh
python3.12 -m unittest -v test_tasks
```

Look for one failure. The test expected two titles and received an empty list. An import error means Python couldn’t load your files. Check the filenames and working directory before continuing.

Replace all of **tasks.py** with the following.

```python
class TaskList:
    def __init__(self):
        self._titles = []

    def add(self, title):
        self._titles.append(title)

    def list_tasks(self):
        return self._titles
```

```sh
python3.12 -m unittest -v test_tasks
```

Expect one passing test. Each call to `add` appends a title. Appending preserves the order in which you entered the tasks.

## Let callers read the list safely

Imagine another part of the program clears its copy of the list after displaying it. Should that erase the tasks? Append these two methods at the end of **test_tasks.py**, inside `TaskListTests`. Keep the four spaces before each `def`. Leave one blank line between methods.

```python
    def test_lists_start_empty_and_are_independent(self):
        first = TaskList()
        first.add("Buy bread")
        second = TaskList()
        self.assertEqual(second.list_tasks(), [])

    def test_listing_returns_a_copy(self):
        tasks = TaskList()
        tasks.add("Buy bread")
        view = tasks.list_tasks()
        view.clear()
        self.assertEqual(tasks.list_tasks(), ["Buy bread"])
```

```sh
python3.12 -m unittest -v test_tasks
```

Expect three tests to run with one failure. Each task list already has its own storage, but `view.clear()` emptied the original list. In **tasks.py**, replace only the `list_tasks` method with this version.

```python
    def list_tasks(self):
        return self._titles.copy()
```

```sh
python3.12 -m unittest -v test_tasks
```

Expect three passes. The caller can now change the returned list without changing the stored titles.

## Remove a task by its displayed number

Append this method inside `TaskListTests` in **test_tasks.py**.

```python
    def test_remove_by_displayed_number(self):
        tasks = TaskList()
        tasks.add("Buy bread")
        tasks.add("Call Sam")
        self.assertEqual(tasks.remove(1), "Buy bread")
        self.assertEqual(tasks.list_tasks(), ["Call Sam"])
        self.assertEqual(tasks.remove(1), "Call Sam")
        self.assertEqual(tasks.list_tasks(), [])
```

```sh
python3.12 -m unittest -v test_tasks
```

Expect one error among four tests. The error names the missing `remove` method. Append that method inside `TaskList` in **tasks.py**.

```python
    def remove(self, number):
        return self._titles.pop(number - 1)
```

```sh
python3.12 -m unittest -v test_tasks
```

Expect four passes. Python lists start at position zero, so displayed number 1 becomes index 0. The `pop` method removes that element and returns its title. The next task moves up immediately.

## Protect the list when the number is invalid

Append this method inside `TaskListTests` in **test_tasks.py**. Each example starts with the same two tasks.

```python
    def test_invalid_number_preserves_tasks(self):
        for number in (0, -1, 3):
            with self.subTest(number=number):
                tasks = TaskList()
                tasks.add("Buy bread")
                tasks.add("Call Sam")
                with self.assertRaises(IndexError):
                    tasks.remove(number)
                self.assertEqual(tasks.list_tasks(), ["Buy bread", "Call Sam"])
```

```sh
python3.12 -m unittest -v test_tasks
```

Five tests run. The cases for 0 and −1 fail because Python accepts negative indexes and removes a task from the end. Number 3 already raises an error. Move the bounds check ahead of the removal so a bad number cannot change the list. Replace only `remove` in **tasks.py**.

```python
    def remove(self, number):
        if not 1 <= number <= len(self._titles):
            raise IndexError("Task number out of range")
        return self._titles.pop(number - 1)
```

```sh
python3.12 -m unittest -v test_tasks
```

Expect `Ran 5 tests` and `OK`. We’ve defined what happens for integer positions. Reading text typed by a user will be a separate job.

## Checkpoint and recovery

Open the [two worked files at this chapter’s fixed checkpoint](https://github.com/vishalkhondre/ai-todo-manager/tree/c3a14dbf8cfb2d753c421bcbb813888ea85320c2/course/checkpoints/01). Compare each file with its namesake in your practice folder. If you’re offline, use a previously downloaded copy.

To recover, keep your practice folder and copy the two checkpoint files together into a **new** folder. Open a terminal in that new folder and run the test command above. Five passing tests give you a working place to continue. You can still compare it with your first attempt.

## Try it

Make a separate copy of your practice folder for this exercise. Return to the original five-test folder before starting chapter 2.

Add a test that stores the same title twice, removes number 2 and checks that one copy remains. This should already pass. For a second example, try removing number 1 from an empty list. What exception do you expect, and what should a later call to `list_tasks()` return?

## Next

Keep `tasks.py` and `test_tasks.py` together. Chapter 2 can build on the same three operations. When another part of the program asks to remove a task, the list already knows how to handle the number.

[Continue to chapter 2 · Give the agent one tool](02-give-the-agent-one-tool.md)
