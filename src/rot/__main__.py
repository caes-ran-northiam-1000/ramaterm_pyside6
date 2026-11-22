import argparse
import sys
from pathlib import Path

# QtWebEngine must be imported before QApplication is created.
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
from PySide6.QtWidgets import QApplication, QMessageBox

from rot import app as registry
from rot.core.logging import configure_logging, get_logger
from rot.core.recovery import RecoveryStore
from rot.core.session import SessionStore
from rot.core.settings import SettingsService
from rot.theme.service import ThemeService
from rot.ui import fonts


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="rot", description="Open a Rama Term project window")
    parser.add_argument(
        "path", nargs="?", default=None, help="project folder (default: current folder)"
    )
    args = parser.parse_args(argv)
    root = Path(args.path or ".").expanduser().resolve()
    if args.path is not None and not root.is_dir():
        print(f"rot: not a directory: {root}", file=sys.stderr)
        sys.exit(2)
    configure_logging()
    qapp = QApplication(sys.argv[:1])
    qapp.setApplicationName("Rama Open Terminal")
    qapp.setOrganizationName("Rama")
    settings_service = SettingsService(SettingsService.default_path())
    loaded = settings_service.load()
    registry.configure_settings(settings_service, loaded.settings)
    if loaded.warning:
        get_logger("settings").warning(loaded.warning)
        QMessageBox.warning(None, "Settings recovered", loaded.warning)
    ThemeService(loaded.settings.theme).apply(qapp)
    fonts.configure(
        terminal=loaded.settings.terminal_font,
        browser=loaded.settings.browser_font,
        editor=loaded.settings.editor_font,
        terminal_style=loaded.settings.terminal_font_style,
        browser_style=loaded.settings.browser_font_style,
        editor_style=loaded.settings.editor_font_style,
    )
    store = SessionStore(SessionStore.default_path())
    recovery = RecoveryStore(RecoveryStore.default_directory())
    registry.configure_sessions(store)
    restored_any = False
    if args.path is None and loaded.settings.restore_session:
        restored = store.load()
        if restored.warning:
            QMessageBox.warning(None, "Workspace recovered", restored.warning)
        for state in restored.windows:
            folder = Path(state.root)
            if folder.is_dir():
                registry.open_window(folder, state)
                restored_any = True
    if not restored_any:
        registry.open_window(root)
    get_logger("app").info("Startup complete: %s", root)
    recovery.prune()
    entries = recovery.entries()
    if entries:
        answer = QMessageBox.question(
            None,
            "Recover unsaved changes",
            "Rama Open Terminal did not close cleanly. Recover "
            f"{len(entries)} unsaved buffer(s)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            recovery.clear()
            entries = ()
    registry.configure_recovery(recovery)
    if entries:
        registry.recover(entries)
    try:
        code = qapp.exec()
    finally:
        registry.configure_settings(None)
        registry.configure_sessions(None)
        registry.configure_recovery(None)
    sys.exit(code)


if __name__ == "__main__":
    main()
