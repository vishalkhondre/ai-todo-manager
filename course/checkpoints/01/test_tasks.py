import unittest

from tasks import TaskList


class TaskListTests(unittest.TestCase):
    def test_add_then_list_in_order(self):
        tasks = TaskList()
        tasks.add("Buy bread")
        tasks.add("Call Sam")
        self.assertEqual(tasks.list_tasks(), ["Buy bread", "Call Sam"])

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

    def test_remove_by_displayed_number(self):
        tasks = TaskList()
        tasks.add("Buy bread")
        tasks.add("Call Sam")
        self.assertEqual(tasks.remove(1), "Buy bread")
        self.assertEqual(tasks.list_tasks(), ["Call Sam"])
        self.assertEqual(tasks.remove(1), "Call Sam")
        self.assertEqual(tasks.list_tasks(), [])

    def test_invalid_number_preserves_tasks(self):
        for number in (0, -1, 3):
            with self.subTest(number=number):
                tasks = TaskList()
                tasks.add("Buy bread")
                tasks.add("Call Sam")
                with self.assertRaises(IndexError):
                    tasks.remove(number)
                self.assertEqual(tasks.list_tasks(), ["Buy bread", "Call Sam"])
