from semantic_kernel.functions import kernel_function


class EditTools:
    def __init__(self, tasks):
        self.tasks = tasks

    @kernel_function(name="AddTask", description="Add one task by its title.")
    def add_task(self, title: str) -> str:
        title = title.strip()
        if not title:
            return "Give the task a title."
        self.tasks.add(title)
        return f"Added: {title}"

    @kernel_function(name="RemoveTask", description="Remove one task by its full title. A partial title returns choices.")
    def remove_task(self, query: str) -> str:
        query = query.strip().casefold()
        if not query:
            return "Give me a title to look for."
        titles = self.tasks.list_tasks()
        exact = [i for i, title in enumerate(titles, 1) if title.strip().casefold() == query]
        if len(exact) == 1:
            removed = self.tasks.remove(exact[0])
            return f"Removed: {removed}"
        if exact:
            return "Several tasks have that exact title. I can't tell them apart."
        choices = [title for title in titles if query in title.casefold()]
        if not choices:
            return "No matching task."
        return "Which task? Give its full title:\n" + "\n".join(choices)


def register_edits(kernel, tasks):
    kernel.add_plugin(EditTools(tasks), plugin_name="Edits")
