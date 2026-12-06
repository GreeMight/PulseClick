"""UI behavior for the turn-based auto-battle tab."""
from __future__ import annotations

from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageOps

from .surfaces import SurfaceLabel
from .theme import FONT, MUTED, RED, ROW, TEXT


class BattleUIMixin:
    def _init_battle(self, profile) -> None:
        self.battle_config = profile.battle_config
        self._battle_thumbnails: dict[str, ctk.CTkImage] = {}
        self.battle_confidence_var = ctk.DoubleVar()
        self.battle_scan_var = ctk.StringVar()
        self.battle_end_misses_var = ctk.StringVar()
        self.battle_start_delay_var = ctk.StringVar()
        self.battle_post_delay_var = ctk.StringVar()

    def _sync_battle_settings_ui(self) -> None:
        config = self.battle_config
        self.battle_confidence_var.set(config.confidence)
        self.battle_scan_var.set(str(config.scan_ms))
        self.battle_end_misses_var.set(str(config.end_misses))
        self.battle_start_delay_var.set(str(config.battle_start_delay_ms))
        self.battle_post_delay_var.set(str(config.post_battle_delay_ms))

    def _battle_confidence_changed(self, value=None) -> None:
        raw_value = self.battle_confidence_var.get() if value is None else value
        self.battle_config.confidence = max(50, min(99, round(float(raw_value))))
        if hasattr(self, "battle_confidence_value"):
            self.battle_confidence_value.configure(text=f"{self.battle_config.confidence}%")
        self._schedule_autosave()

    def _apply_battle_settings_from_ui(self) -> None:
        try:
            scan = int(self.battle_scan_var.get().strip())
            end_misses = int(self.battle_end_misses_var.get().strip())
            start_delay = int(self.battle_start_delay_var.get().strip())
            post_delay = int(self.battle_post_delay_var.get().strip())
        except ValueError as exc:
            raise ValueError(self.t("error.battle_numbers")) from exc
        if (not 100 <= scan <= 10000 or not 1 <= end_misses <= 20
                or not 0 <= start_delay <= 60000 or not 0 <= post_delay <= 60000):
            raise ValueError(self.t("error.battle_numbers"))
        self._battle_confidence_changed()
        self.battle_config.scan_ms = scan
        self.battle_config.end_misses = end_misses
        self.battle_config.battle_start_delay_ms = start_delay
        self.battle_config.post_battle_delay_ms = post_delay

    def _choose_battle_image(self, kind: str) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        title = self.t(f"battle.{kind}_image")
        path = filedialog.askopenfilename(
            parent=self, title=title,
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp")],
        )
        if not path:
            return
        try:
            with Image.open(path) as image:
                image.verify()
            destination = self._copy_asset(path, f"battle-{kind}")
        except Exception:
            self.toast(self.t("error.fishing_image"), error=True)
            return
        setattr(self.battle_config, f"{kind}_path", str(destination))
        self._refresh_battle_images()
        self._autosave()
        self.toast(self.t("battle.image_loaded"))

    def _delete_battle_image(self, kind: str) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        setattr(self.battle_config, f"{kind}_path", "")
        self._refresh_battle_images()
        self._autosave()
        self.toast(self.t("fishing.deleted"))

    def _refresh_battle_images(self) -> None:
        boxes = getattr(self, "battle_preview_boxes", None)
        if not boxes:
            return
        self._battle_thumbnails = {}
        for kind, box in boxes.items():
            for child in box.winfo_children():
                child.destroy()
            path = Path(getattr(self.battle_config, f"{kind}_path"))
            if not path.is_file():
                SurfaceLabel(
                    box, text=self.t("battle.no_image"), text_color=MUTED,
                    fg_color="transparent", bg_color=ROW,
                    font=ctk.CTkFont(FONT, 11),
                ).pack(expand=True, pady=20)
                continue
            try:
                with Image.open(path) as opened:
                    preview = ImageOps.contain(opened.convert("RGB"), (76, 52))
                thumbnail = ctk.CTkImage(preview, preview, size=preview.size)
                self._battle_thumbnails[kind] = thumbnail
                SurfaceLabel(
                    box, text="", image=thumbnail, width=82, height=56,
                    fg_color="transparent", bg_color=ROW,
                ).pack(side="left", padx=8, pady=5)
                SurfaceLabel(
                    box, text=path.name, text_color=TEXT, anchor="w", wraplength=220,
                    fg_color="transparent", bg_color=ROW,
                    font=ctk.CTkFont(FONT, 11, "bold"),
                ).pack(side="left", fill="x", expand=True, padx=(0, 8))
            except Exception:
                SurfaceLabel(
                    box, text=self.t("error.fishing_image"), text_color=RED,
                    fg_color="transparent", bg_color=ROW,
                    font=ctk.CTkFont(FONT, 11),
                ).pack(expand=True, pady=20)

    def _start_battle(self) -> None:
        if self._capture_active:
            self.toast(self.t("error.capture_first"), error=True)
            return
        try:
            self._apply_settings_from_ui()
            self._apply_battle_settings_from_ui()
        except ValueError as exc:
            self.toast(str(exc), error=True)
            return
        if not any(action.enabled for action in self.actions):
            self.toast(self.t("error.no_actions"), error=True)
            return
        if not self.battle_config.is_ready or not all((
            Path(self.battle_config.indicator_path).is_file(),
            Path(self.battle_config.auto_path).is_file(),
        )):
            self.toast(self.t("error.battle_images"), error=True)
            return
        self._autosave()
        if not self.engine.start_battle(self.actions, self.battle_config, self.settings):
            return
        self.running_mode = "battle"
        self.battle_status_label.configure(text=self.t("battle.waiting"))
        self.progressbar.set(0)
        self.progress_label.configure(text=self.t("battle.progress", battles=0, completed=0))
        self._set_running_ui(True)
        if self.settings.minimize_on_start:
            self.after(250, self._minimize_for_run)

    def _on_battle_progress(self, battles: int, completed: int) -> None:
        if self._closing or self.running_mode != "battle":
            return
        self.progress_label.configure(text=self.t(
            "battle.progress", battles=battles, completed=completed,
        ))
