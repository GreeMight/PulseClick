"""Thread-safe GitHub release checks and a compact in-app update banner."""
from __future__ import annotations

import os
import threading
import time
import webbrowser

import customtkinter as ctk

from . import __version__
from .surfaces import SurfaceLabel
from .theme import BORDER, FONT, LAVENDER, MUTED, PURPLE, PURPLE_HOVER, TEXT
from .updates import ReleaseInfo, cached_release, fetch_latest_release, is_newer_version


class UpdateUIMixin:
    """Adds release notifications without doing network I/O on Tk's thread."""

    CHECK_INTERVAL = 6 * 60 * 60

    def _initialize_updates(self) -> None:
        self.update_banner = None
        self._update_release: ReleaseInfo | None = None
        self._update_checking = False
        self._update_after = None
        release = cached_release(
            self.settings.update_latest_version,
            f"v{self.settings.update_latest_version}" if self.settings.update_latest_version else "",
            self.settings.update_release_url,
        )
        if release and is_newer_version(release.version):
            self._update_release = release
            self._show_update_banner(release)
        # Isolated UI test profiles must never trigger unsolicited network work.
        if self.settings.update_notifications and not os.environ.get("PULSECLICK_PROFILE_PATH"):
            self._update_after = self.after(1200, lambda: self.check_for_updates(False))

    def _refresh_update_banner(self) -> None:
        """Recreate the optional banner after a language or interface rebuild."""
        self._hide_update_banner()
        release = getattr(self, "_update_release", None)
        if release and is_newer_version(release.version):
            self._show_update_banner(release)

    def _update_notifications_changed(self) -> None:
        enabled = bool(self.update_notifications_var.get())
        self.settings.update_notifications = enabled
        if not enabled:
            self._hide_update_banner()
        self._autosave()
        if enabled:
            self.check_for_updates(False)

    def check_for_updates(self, manual: bool = True) -> bool:
        if self._closing or getattr(self, "_update_checking", False):
            return False
        if not manual:
            if not self.settings.update_notifications or os.environ.get("PULSECLICK_PROFILE_PATH"):
                return False
            if time.time() - self.settings.update_last_check < self.CHECK_INTERVAL:
                return False
        self._update_checking = True
        if hasattr(self, "update_check_button"):
            self.update_check_button.configure(
                state="disabled", text=self.t("updates.checking"),
            )

        def worker() -> None:
            try:
                release = fetch_latest_release()
            except Exception as exc:
                message = str(exc)
                self._ui_events.put(
                    lambda message=message: self._update_request_finished(None, manual, message)
                )
            else:
                self._ui_events.put(
                    lambda release=release: self._update_request_finished(release, manual)
                )

        threading.Thread(target=worker, name="PulseClick update check", daemon=True).start()
        return True

    def _update_request_finished(
        self, release: ReleaseInfo | None, manual: bool = False, error: str = "",
    ) -> None:
        """Apply a worker result on the UI thread; tests may inject a release."""
        self._update_checking = False
        if self._closing:
            return
        if hasattr(self, "update_check_button"):
            self.update_check_button.configure(
                state="normal", text=self.t("updates.check"),
            )
        if error or release is None:
            if manual:
                self.toast(self.t("updates.error"), error=True)
            return

        self.settings.update_last_check = int(time.time())
        self.settings.update_latest_version = release.version
        self.settings.update_release_url = release.url
        if is_newer_version(release.version):
            self._update_release = release
            if release.version != self.settings.update_dismissed_version or manual:
                self._show_update_banner(release)
            if manual:
                self.toast(self.t("updates.available", version=release.version))
        else:
            self._update_release = None
            self._hide_update_banner()
            if manual:
                self.toast(self.t("updates.current", version=__version__))
        self._autosave()

    def _show_update_banner(self, release: ReleaseInfo) -> None:
        if self._closing or not is_newer_version(release.version):
            return
        self._hide_update_banner()
        frame = ctk.CTkFrame(
            self, width=330, height=86, corner_radius=16,
            fg_color="#17142A", bg_color=self.panel_color,
            border_width=1, border_color=PURPLE,
        )
        frame.place(relx=1.0, x=-20, y=86, anchor="ne")
        frame.pack_propagate(False)
        SurfaceLabel(
            frame, text=self.t("updates.title"), text_color=TEXT,
            fg_color="transparent", bg_color="#17142A",
            font=ctk.CTkFont(FONT, 12, "bold"),
        ).place(x=16, y=11)
        SurfaceLabel(
            frame, text=self.t("updates.version", version=release.version, current=__version__),
            text_color=LAVENDER, fg_color="transparent", bg_color="#17142A",
            font=ctk.CTkFont(FONT, 10),
        ).place(x=16, y=34)
        ctk.CTkButton(
            frame, text=self.t("updates.download"), width=106, height=28,
            corner_radius=9, fg_color=PURPLE, hover_color=PURPLE_HOVER,
            bg_color="#17142A", text_color="#FFFFFF",
            font=ctk.CTkFont(FONT, 10, "bold"), command=self._open_update_release,
        ).place(x=16, y=54)
        ctk.CTkButton(
            frame, text="×", width=28, height=28, corner_radius=8,
            fg_color="transparent", hover_color="#29223F", bg_color="#17142A",
            border_width=1, border_color=BORDER, text_color=MUTED,
            font=ctk.CTkFont(FONT, 15), command=self._dismiss_update,
        ).place(x=286, y=10)
        frame.lift()
        self.update_banner = frame
        self._apply_typography(frame)

    def _hide_update_banner(self) -> None:
        banner = getattr(self, "update_banner", None)
        self.update_banner = None
        if banner is not None:
            try:
                banner.destroy()
            except Exception:
                pass

    def _dismiss_update(self) -> None:
        release = getattr(self, "_update_release", None)
        if release:
            self.settings.update_dismissed_version = release.version
        self._hide_update_banner()
        self._autosave()

    def _open_update_release(self) -> None:
        release = getattr(self, "_update_release", None)
        if release:
            # Open the validated official release page; never download or run a file.
            webbrowser.open(release.url, new=2)
