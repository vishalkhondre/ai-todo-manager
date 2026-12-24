class TaskList:
    def __init__(self):
        self._titles = []

    def add(self, title):
        self._titles.append(title)

    def list_tasks(self):
        return self._titles.copy()

    def remove(self, number):
        if not 1 <= number <= len(self._titles):
            raise IndexError("Task number out of range")
        return self._titles.pop(number - 1)
