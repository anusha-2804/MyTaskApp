from task_data import TASKS


class TaskManager:

    def get_tasks(self, category):
        """Return unfinished tasks first, followed by completed tasks."""
        tasks = TASKS.get(category, [])

        return sorted(
            tasks,
            key=lambda task: task.get("completed", False)
        )

    def complete_task(self, task):
        """Mark a task as completed."""
        task["completed"] = True