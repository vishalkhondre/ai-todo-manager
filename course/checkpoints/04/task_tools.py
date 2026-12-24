from semantic_kernel.functions import kernel_function

from tasks import TaskList


class TaskTools:
    def __init__(self, tasks: TaskList):
        self.tasks = tasks

    @kernel_function(name="ListTasks", description="List the current tasks in numbered order.")
    def list_tasks(self) -> str:
        titles = self.tasks.list_tasks()
        if not titles:
            return "No tasks yet!"
        return "\n".join(f"{number}. {title}" for number, title in enumerate(titles, 1))


def register_tools(kernel, tasks):
    kernel.add_plugin(TaskTools(tasks), plugin_name="Tasks")
