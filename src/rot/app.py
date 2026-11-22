"""Window registry: one process, many independent Rama Term windows."""

from dataclasses import replace
from pathlib import Path

from rot.core.logging import get_logger
from rot.core.recovery import RecoveryEntry, RecoveryStore
from rot.core.session import SessionStore, WindowState
from rot.core.settings import Settings, SettingsService

_windows: list = []
_session_store: SessionStore | None = None
_recovery_store: RecoveryStore | None = None
_settings_service: SettingsService | None = None
_settings: Settings | None = None
_quitting = False

_FONT_FIELDS = {
    "terminal": ("terminal_font", "terminal_font_style"),
    "browser": ("browser_font", "browser_font_style"),
    "editor": ("editor_font", "editor_font_style"),
}


def configure_settings(service: SettingsService | None, settings: Settings | None = None) -> None:
    """Enable persistent preferences for this process; tests leave it unconfigured."""
    global _settings_service, _settings
    _settings_service = service
    _settings = settings


def persistence_enabled() -> bool:
    return _settings_service is not None


def windows() -> tuple:
    return tuple(_windows)


def current_settings() -> Settings:
    global _settings
    if _settings is None:
        if _settings_service is None:
            _settings = Settings()
        else:
            loaded = _settings_service.load()
            _settings = loaded.settings
            if loaded.warning:
                get_logger("settings").warning(loaded.warning)
    return _settings


def update_settings(settings: Settings) -> Settings:
    """Validate, persist, and apply one preferences snapshot to every window."""
    global _settings
    validated = Settings.from_json(
        {**settings.__dict__, "recent_projects": list(settings.recent_projects)}
    )
    service = _settings_service or SettingsService(SettingsService.default_path())
    service.save(validated)
    _settings = validated
    for window in _windows:
        apply = getattr(window, "apply_preferences", None)
        if callable(apply):
            apply(validated)
    return validated


def recent_projects() -> tuple[str, ...]:
    if _settings_service is None:
        return ()
    return current_settings().recent_projects


def record_project(root: Path) -> None:
    if _settings_service is None:
        return
    normalized = str(Path(root).resolve())
    settings = current_settings()
    recent = tuple(path for path in settings.recent_projects if path != normalized)
    try:
        update_settings(replace(settings, recent_projects=(normalized, *recent[:19])))
    except OSError as error:
        get_logger("settings").warning("Could not record recent project: %s", error)


def clear_recent_projects() -> None:
    if _settings_service is None:
        return
    try:
        update_settings(replace(current_settings(), recent_projects=()))
    except OSError as error:
        get_logger("settings").warning("Could not clear recent projects: %s", error)


def configure_sessions(store: SessionStore | None) -> None:
    """Enable or disable workspace persistence for this process."""
    global _session_store, _quitting
    _session_store = store
    _quitting = False
    if store is None:
        return
    from PySide6.QtWidgets import QApplication

    qapp = QApplication.instance()
    if qapp is not None:
        qapp.aboutToQuit.connect(_on_about_to_quit)


def load_sessions():
    from rot.core.session import SessionLoad

    if _session_store is None:
        return SessionLoad()
    return _session_store.load()


def configure_recovery(store: RecoveryStore | None) -> None:
    global _recovery_store
    _recovery_store = store
    for window in _windows:
        window.recovery_store = store


def recover(entries: tuple[RecoveryEntry, ...]) -> None:
    """Attach recovered buffers to matching windows, creating one if needed."""
    if not _windows:
        return
    for entry in entries:
        window = next(
            (w for w in _windows if w.window_id == entry.window_id), None
        )
        if window is None:
            window = next(
                (w for w in _windows if str(w.root) == entry.project), None
            )
        if window is None:
            folder = Path(entry.project)
            if folder.is_dir():
                window = open_window(folder)
            elif _windows:
                window = _windows[0]
        if window is None:
            continue
        window.viewer.recover((entry,))
        window.show()
        window.raise_()


def save_sessions() -> None:
    if _session_store is None:
        return
    try:
        _session_store.save(tuple(window.window_state() for window in _windows))
    except OSError:
        pass


def _on_about_to_quit() -> None:
    global _quitting
    _quitting = True
    if _windows:
        save_sessions()


def _on_window_closed(window) -> None:
    from PySide6.QtWidgets import QApplication

    state = window._closing_state
    if window in _windows:
        _windows.remove(window)
    if _session_store is None or _quitting:
        return
    qapp = QApplication.instance()
    quit_on_close = bool(qapp and qapp.quitOnLastWindowClosed())
    if quit_on_close and not _windows and state is not None:
        # The last window closing also quits the app: keep its workspace for relaunch.
        try:
            _session_store.save((state,))
        except OSError:
            pass
        return
    save_sessions()


def open_window(root: Path, restore: WindowState | None = None):
    from rot.ui.main import MainWindow

    w = MainWindow(Path(root), restore)
    w.recovery_store = _recovery_store
    _windows.append(w)
    w.closed.connect(_on_window_closed)
    w.show()
    record_project(Path(root))
    get_logger("window").info("Opened project window: %s", w.root)
    return w


def set_theme(name: str) -> None:
    """Apply a theme to every window and persist it as the default."""
    from PySide6.QtWidgets import QApplication

    from rot.theme import set_active_theme

    qapp = QApplication.instance()
    if qapp is None:
        return
    set_active_theme(qapp, name)
    try:
        update_settings(replace(current_settings(), theme=name))
    except OSError as error:
        get_logger("settings").warning("Could not save theme: %s", error)
        for window in _windows:
            page = getattr(window, "settings_page", None)
            if page is not None:
                page.set_active(name)


def set_font(area: str, family: str, style: str = "") -> None:
    """Apply a family and variant to every window and persist it as the default."""
    from rot.ui import fonts

    if area not in fonts.AREAS:
        return
    fonts.set_choice(area, family, style)
    for window in _windows:
        apply = getattr(window, "apply_fonts", None)
        if callable(apply):
            apply()
    family_field, style_field = _FONT_FIELDS[area]
    try:
        update_settings(
            replace(
                current_settings(),
                **{
                    family_field: fonts.family(area),
                    style_field: fonts.style(area),
                },
            )
        )
    except OSError as error:
        get_logger("settings").warning("Could not save font choice: %s", error)
