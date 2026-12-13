from collections.abc import Callable
from importlib import import_module
from typing import Protocol


class NativeMediaControls(Protocol):
    def update(self, player: object) -> None: ...

    def close(self) -> None: ...


def create_native_media_controls(
    system: str,
    window_handle: int,
    command_callback: Callable[[str], None],
) -> NativeMediaControls:
    if system == "Windows":
        WindowsSMTC = import_module("tmusic.platforms.windows_smtc").WindowsSMTC
        return WindowsSMTC(window_handle, command_callback)
    if system == "Darwin":
        MacOSNowPlaying = import_module(
            "tmusic.platforms.macos_nowplaying"
        ).MacOSNowPlaying
        return MacOSNowPlaying(command_callback)
    raise RuntimeError(f"Native media controls are not supported on {system}.")
