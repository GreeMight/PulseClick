"""Turn-based battle detection and exploration/battle state transitions."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PIL import Image

from .fishing import ImageMatcher, capture_virtual_screen
from .models import BattleConfig, FishingTarget


@dataclass(frozen=True)
class BattleObservation:
    indicator_found: bool
    auto_center: tuple[int, int] | None = None


@dataclass(frozen=True)
class BattleDecision:
    in_battle: bool
    entered: bool = False
    exited: bool = False
    auto_center: tuple[int, int] | None = None


class BattleState:
    """Keep exploration suspended until the battle marker is stably absent."""

    def __init__(self, config: BattleConfig) -> None:
        self.end_misses = config.end_misses
        self.in_battle = False
        self.auto_clicked = False
        self.missed_scans = 0
        self.battles_completed = 0

    def observe(
        self,
        indicator_found: bool,
        auto_center: tuple[int, int] | None = None,
    ) -> BattleDecision:
        entered = False
        exited = False
        click_center = None

        if indicator_found:
            self.missed_scans = 0
            if not self.in_battle:
                self.in_battle = True
                self.auto_clicked = False
                entered = True
            if not self.auto_clicked and auto_center is not None:
                self.auto_clicked = True
                click_center = auto_center
        elif self.in_battle:
            self.missed_scans += 1
            if self.missed_scans >= self.end_misses:
                self.in_battle = False
                self.auto_clicked = False
                self.missed_scans = 0
                self.battles_completed += 1
                exited = True

        return BattleDecision(self.in_battle, entered, exited, click_center)


class ScreenBattleMonitor:
    """Capture once per scan and match only the templates needed by that phase."""

    def __init__(
        self,
        config: BattleConfig,
        capture: Callable[[], tuple[Image.Image, tuple[int, int]]] = capture_virtual_screen,
        matcher_factory: Callable[[list[FishingTarget]], ImageMatcher] = ImageMatcher,
    ) -> None:
        self.config = config
        self.capture = capture
        self.indicator_matcher = matcher_factory([FishingTarget(
            id="battle-indicator", path=config.indicator_path, name="Battle indicator",
        )])
        self.auto_matcher = matcher_factory([FishingTarget(
            id="battle-auto", path=config.auto_path, name="Auto battle",
        )])

    def scan(self, need_auto: bool, should_stop: Callable[[], bool]) -> BattleObservation:
        screenshot, origin = self.capture()
        indicator = self.indicator_matcher.find(
            screenshot, self.config.confidence, should_stop=should_stop,
        )
        if indicator is None:
            return BattleObservation(False)
        auto_center = None
        if need_auto:
            auto = self.auto_matcher.find(
                screenshot, self.config.confidence, should_stop=should_stop,
            )
            if auto is not None:
                x, y = auto.center
                auto_center = origin[0] + x, origin[1] + y
        return BattleObservation(True, auto_center)
