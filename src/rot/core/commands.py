from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class Command:
    command_id: str
    title: str
    handler: Callable[[], object]
    shortcut: QKeySequence | str | None = None
    enabled: Callable[[], bool] | None = None
    reason: Callable[[], str | None] | None = None


class CommandRegistry:
    def __init__(self):
        self._commands: dict[str, Command] = {}
        self._overrides: dict[str, str] = {}
        self._actions: dict[str, QAction] = {}

    def register(self, command: Command) -> None:
        if not command.command_id or command.command_id in self._commands:
            raise ValueError(f"Command ID is empty or already registered: {command.command_id!r}")
        self._commands[command.command_id] = command

    def get(self, command_id: str) -> Command:
        try:
            return self._commands[command_id]
        except KeyError as error:
            raise KeyError(f"Unknown command: {command_id}") from error

    def commands(self) -> tuple[Command, ...]:
        return tuple(self._commands.values())

    def set_overrides(self, bindings: dict[str, str]) -> None:
        self._overrides = {
            command_id: sequence
            for command_id, sequence in bindings.items()
            if command_id in self._commands
        }
        for command_id, action in self._actions.items():
            self._apply_shortcut(action, command_id)

    @property
    def overrides(self) -> dict[str, str]:
        return dict(self._overrides)

    def default_binding(self, command_id: str) -> str:
        command = self.get(command_id)
        if command.shortcut is None:
            return ""
        return QKeySequence(command.shortcut).toString(QKeySequence.SequenceFormat.PortableText)

    def binding(self, command_id: str) -> str:
        if command_id in self._overrides:
            return self._overrides[command_id]
        return self.default_binding(command_id)

    def is_enabled(self, command_id: str) -> bool:
        command = self.get(command_id)
        return command.enabled is None or bool(command.enabled())

    def disabled_reason(self, command_id: str) -> str:
        if self.is_enabled(command_id):
            return ""
        command = self.get(command_id)
        if command.reason is not None:
            return command.reason() or "Unavailable"
        return "Unavailable"

    def conflicts(self) -> dict[str, tuple[str, ...]]:
        used: dict[str, list[str]] = {}
        for command_id in self._commands:
            sequence = self.binding(command_id)
            if sequence:
                used.setdefault(sequence, []).append(command_id)
        return {
            sequence: tuple(command_ids)
            for sequence, command_ids in used.items()
            if len(command_ids) > 1
        }

    def create_action(self, command_id: str, parent: QWidget) -> QAction:
        command = self.get(command_id)
        action = QAction(command.title, parent)
        self._apply_shortcut(action, command_id)
        self.refresh_action(action, command_id)
        action.triggered.connect(lambda _checked=False: command.handler())
        self._actions[command_id] = action
        return action

    def refresh_action(self, action: QAction, command_id: str) -> None:
        enabled = self.is_enabled(command_id)
        action.setEnabled(enabled)
        action.setToolTip("" if enabled else self.disabled_reason(command_id))
        action.setStatusTip("" if enabled else self.disabled_reason(command_id))

    def refresh_actions(self) -> None:
        for command_id, action in self._actions.items():
            self.refresh_action(action, command_id)

    def _apply_shortcut(self, action: QAction, command_id: str) -> None:
        sequence = self.binding(command_id)
        action.setShortcut(QKeySequence(sequence) if sequence else QKeySequence())
