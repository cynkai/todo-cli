"""Command-line interface for the todo manager."""

from __future__ import annotations

from contextlib import contextmanager
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Final, assert_never
from uuid import uuid4

import typer
from pydantic import ValidationError

from todo_cli.models import (
    TaskId,
    TaskNotFound,
    TodoList,
    add_task,
    complete_task,
    delete_task,
    edit_task,
    reopen_task,
)
from todo_cli.storage import InvalidDataFileError, load_tasks, update_tasks

if TYPE_CHECKING:
    from collections.abc import Generator

DEFAULT_DATA_FILE: Final = Path("tasks.json")
DataFileOption = Annotated[
    Path,
    typer.Option("--data-file", help="Path to the JSON data file."),
]
TaskIdArgument = Annotated[str, typer.Argument(help="ID of the task.")]
TitleArgument = Annotated[str, typer.Argument(help="Task title.")]


class TaskFilter(StrEnum):
    """Select which tasks the list command shows."""

    ALL = "all"
    PENDING = "pending"
    COMPLETED = "completed"


app = typer.Typer(help="Manage a JSON-backed todo list.", no_args_is_help=True)


def _report_not_found(result: TaskNotFound) -> None:
    typer.echo(f"Task not found: {result.task_id}", err=True)
    raise typer.Exit(code=1)


@contextmanager
def _handle_storage_errors(data_file: Path) -> Generator[None]:
    try:
        yield
    except InvalidDataFileError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    except OSError as error:
        typer.echo(f"Cannot access todo data file {data_file}: {error}", err=True)
        raise typer.Exit(code=1) from error


@app.command()
def add(
    title: TitleArgument,
    data_file: DataFileOption = DEFAULT_DATA_FILE,
) -> None:
    """Add a task."""
    task_id = TaskId(str(uuid4()))
    try:
        with _handle_storage_errors(data_file):
            _ = update_tasks(data_file, lambda todo: add_task(todo, task_id, title))
    except ValidationError as error:
        typer.echo(f"Invalid task title: {error.errors()[0]['msg']}", err=True)
        raise typer.Exit(code=2) from error
    typer.echo(f"Added: {task_id}")


@app.command("list")
def list_tasks(
    data_file: DataFileOption = DEFAULT_DATA_FILE,
    status: Annotated[TaskFilter, typer.Option(help="Filter tasks by status.")] = (
        TaskFilter.ALL
    ),
) -> None:
    """List tasks."""
    with _handle_storage_errors(data_file):
        todo_list = load_tasks(data_file)
    tasks = [
        task
        for task in todo_list.tasks
        if status is TaskFilter.ALL
        or task.completed == (status is TaskFilter.COMPLETED)
    ]
    if not tasks:
        qualifier = "" if status is TaskFilter.ALL else f"{status} "
        typer.echo(f"No {qualifier}tasks.")
        return
    for task in tasks:
        label = "completed" if task.completed else "pending"
        typer.echo(f"{task.id}\t[{label}]\t{task.title}")


@app.command()
def complete(
    task_id: TaskIdArgument,
    data_file: DataFileOption = DEFAULT_DATA_FILE,
) -> None:
    """Mark a task complete."""
    with _handle_storage_errors(data_file):
        result = update_tasks(
            data_file, lambda todo: complete_task(todo, TaskId(task_id))
        )
    match result:
        case TodoList():
            typer.echo(f"Completed: {task_id}")
        case TaskNotFound():
            _report_not_found(result)
        case unreachable:
            assert_never(unreachable)


@app.command()
def reopen(
    task_id: TaskIdArgument,
    data_file: DataFileOption = DEFAULT_DATA_FILE,
) -> None:
    """Move a completed task back to pending."""
    with _handle_storage_errors(data_file):
        result = update_tasks(
            data_file, lambda todo: reopen_task(todo, TaskId(task_id))
        )
    match result:
        case TodoList():
            typer.echo(f"Reopened: {task_id}")
        case TaskNotFound():
            _report_not_found(result)
        case unreachable:
            assert_never(unreachable)


@app.command()
def edit(
    task_id: TaskIdArgument,
    title: TitleArgument,
    data_file: DataFileOption = DEFAULT_DATA_FILE,
) -> None:
    """Change a task title."""
    try:
        with _handle_storage_errors(data_file):
            result = update_tasks(
                data_file,
                lambda todo: edit_task(todo, TaskId(task_id), title),
            )
    except ValidationError as error:
        typer.echo(f"Invalid task title: {error.errors()[0]['msg']}", err=True)
        raise typer.Exit(code=2) from error
    match result:
        case TodoList():
            typer.echo(f"Updated: {task_id}")
        case TaskNotFound():
            _report_not_found(result)
        case unreachable:
            assert_never(unreachable)


@app.command()
def delete(
    task_id: TaskIdArgument,
    data_file: DataFileOption = DEFAULT_DATA_FILE,
) -> None:
    """Delete a task."""
    with _handle_storage_errors(data_file):
        result = update_tasks(
            data_file, lambda todo: delete_task(todo, TaskId(task_id))
        )
    match result:
        case TodoList():
            typer.echo(f"Deleted: {task_id}")
        case TaskNotFound():
            _report_not_found(result)
        case unreachable:
            assert_never(unreachable)
