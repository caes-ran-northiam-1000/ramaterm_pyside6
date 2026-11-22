from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QStandardPaths

from rot.theme.tokens import DEFAULT_THEME, THEMES

SCHEMA_VERSION = 2
AUTOSAVE_MODES = ("off", "after_delay")
CURSOR_STYLES = ("bar", "block", "underline")
DOCK_POSITIONS = ("bottom", "right")


class SettingsValidationError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    schema_version: int = SCHEMA_VERSION
    theme: str = DEFAULT_THEME
    sidebar_width: int = 360
    terminal_scrollback: int = 10_000
    terminal_font: str = ""
    browser_font: str = ""
    editor_font: str = ""
    terminal_font_style: str = ""
    browser_font_style: str = ""
    editor_font_style: str = ""
    restore_session: bool = True
    confirm_terminal_close: bool = True
    show_hidden_files: bool = False
    drawer_expanded: bool = True
    terminal_visible: bool = False
    editor_tab_size: int = 4
    editor_insert_spaces: bool = True
    editor_word_wrap: bool = False
    editor_line_numbers: bool = True
    editor_auto_indent: bool = True
    editor_format_on_save: bool = False
    editor_autosave: str = "off"
    editor_large_file_mb: int = 5
    terminal_shell: str = ""
    terminal_environment: str = ""
    terminal_cursor_style: str = "bar"
    terminal_copy_on_select: bool = False
    terminal_shell_integration: bool = True
    terminal_dock_position: str = "bottom"
    terminal_font_size: float = 10.4
    terminal_line_height: float = 1.0
    search_includes: str = ""
    search_excludes: str = ""
    git_executable: str = ""
    git_refresh_seconds: int = 8
    keybindings: dict[str, str] = field(default_factory=dict)
    recent_projects: tuple[str, ...] = ()

    @classmethod
    def from_json(cls, raw: object) -> Settings:
        if not isinstance(raw, dict):
            raise SettingsValidationError("Settings root must be a JSON object")
        allowed = set(cls.__dataclass_fields__)
        extra = set(raw) - allowed - {"inspector_width", "appearance"}
        if extra:
            raise SettingsValidationError(f"Unknown settings: {', '.join(sorted(extra))}")
        version = raw.get("schema_version", SCHEMA_VERSION)
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version not in (1, SCHEMA_VERSION)
        ):
            raise SettingsValidationError("Unsupported settings schema version")
        values = {**asdict(cls()), **{key: value for key, value in raw.items() if key in allowed}}
        values["schema_version"] = SCHEMA_VERSION
        if "theme" not in raw and "appearance" in raw:
            legacy = raw["appearance"]
            if legacy in ("auto", "dark"):
                values["theme"] = "midnight"
            elif legacy == "light":
                values["theme"] = "paper"
            else:
                raise SettingsValidationError("appearance must be auto, dark, or light")
        if values["theme"] not in THEMES:
            raise SettingsValidationError(f"theme must be one of: {', '.join(THEMES)}")
        for key, low, high in (
            ("sidebar_width", 180, 560),
            ("terminal_scrollback", 100, 1_000_000),
            ("editor_tab_size", 1, 16),
            ("editor_large_file_mb", 1, 1000),
            ("git_refresh_seconds", 0, 600),
        ):
            value = values[key]
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise SettingsValidationError(f"{key} must be an integer from {low} to {high}")
        for key in (
            "restore_session",
            "confirm_terminal_close",
            "show_hidden_files",
            "drawer_expanded",
            "terminal_visible",
            "editor_insert_spaces",
            "editor_word_wrap",
            "editor_line_numbers",
            "editor_auto_indent",
            "editor_format_on_save",
            "terminal_copy_on_select",
            "terminal_shell_integration",
        ):
            if not isinstance(values[key], bool):
                raise SettingsValidationError(f"{key} must be a boolean")
        for key, low, high in (
            ("terminal_font_size", 6.0, 32.0),
            ("terminal_line_height", 0.8, 2.0),
        ):
            value = values[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SettingsValidationError(f"{key} must be a number from {low} to {high}")
            numeric = float(value)
            if not low <= numeric <= high:
                raise SettingsValidationError(f"{key} must be a number from {low} to {high}")
            values[key] = numeric
        if values["editor_autosave"] not in AUTOSAVE_MODES:
            raise SettingsValidationError(
                f"editor_autosave must be one of: {', '.join(AUTOSAVE_MODES)}"
            )
        if values["terminal_cursor_style"] not in CURSOR_STYLES:
            raise SettingsValidationError(
                f"terminal_cursor_style must be one of: {', '.join(CURSOR_STYLES)}"
            )
        if values["terminal_dock_position"] not in DOCK_POSITIONS:
            raise SettingsValidationError(
                f"terminal_dock_position must be one of: {', '.join(DOCK_POSITIONS)}"
            )
        for key, limit in (
            ("terminal_font", 200),
            ("browser_font", 200),
            ("editor_font", 200),
            ("terminal_font_style", 200),
            ("browser_font_style", 200),
            ("editor_font_style", 200),
            ("terminal_shell", 1024),
            ("terminal_environment", 20_000),
            ("search_includes", 2_000),
            ("search_excludes", 2_000),
            ("git_executable", 1024),
        ):
            value = values[key]
            if not isinstance(value, str) or len(value) > limit:
                raise SettingsValidationError(
                    f"{key} must be a string of at most {limit} characters"
                )
        bindings = values["keybindings"]
        if not isinstance(bindings, dict):
            raise SettingsValidationError("keybindings must be an object")
        for command_id, sequence in bindings.items():
            if (
                not isinstance(command_id, str)
                or not command_id
                or len(command_id) > 100
                or not isinstance(sequence, str)
                or len(sequence) > 100
            ):
                raise SettingsValidationError(
                    "keybindings must map command IDs to shortcut strings"
                )
        recent = values["recent_projects"]
        if isinstance(recent, list):
            recent = tuple(recent)
        if not isinstance(recent, tuple) or not all(
            isinstance(project, str) and project and len(project) <= 4096 for project in recent
        ):
            raise SettingsValidationError("recent_projects must be a list of project paths")
        values["recent_projects"] = recent[:20]
        return cls(**values)


@dataclass(frozen=True)
class SettingsLoad:
    settings: Settings
    warning: str | None = None


class SettingsService:
    def __init__(self, path: Path):
        self.path = path

    @classmethod
    def default_path(cls) -> Path:
        if sys.platform == "darwin":
            return Path.home() / "Library" / "Application Support" / "ROT" / "settings.json"
        root = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        return Path(root) / "settings.json"

    def load(self) -> SettingsLoad:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            migrated = (
                isinstance(raw, dict)
                and type(raw.get("schema_version")) is int
                and raw.get("schema_version") == 1
            )
            if migrated:
                self._backup_migrated_file()
            settings = Settings.from_json(raw)
            if migrated:
                try:
                    self.save(settings)
                except OSError:
                    pass
            return SettingsLoad(settings)
        except FileNotFoundError:
            return SettingsLoad(Settings())
        except (OSError, json.JSONDecodeError, SettingsValidationError) as error:
            backup = self._backup_invalid_file()
            suffix = f" Invalid settings were backed up to {backup}." if backup else ""
            return SettingsLoad(Settings(), f"Could not load settings: {error}.{suffix}")

    def save(self, settings: Settings) -> None:
        validated = Settings.from_json(asdict(settings))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(asdict(validated), stream, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        except BaseException:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise

    def _backup_invalid_file(self) -> Path | None:
        if not self.path.exists():
            return None
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        backup = self.path.with_name(f"{self.path.name}.invalid-{timestamp}-{uuid4().hex}")
        try:
            os.replace(self.path, backup)
        except OSError:
            return None
        return backup

    def _backup_migrated_file(self) -> Path | None:
        if not self.path.exists():
            return None
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        backup = self.path.with_name(f"{self.path.name}.v1-backup-{timestamp}")
        try:
            shutil.copy2(self.path, backup)
        except OSError:
            return None
        return backup
