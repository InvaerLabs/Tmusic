from __future__ import annotations

from collections.abc import Callable


class WindowsSMTC:
    """Expose playback state and transport commands through Windows SMTC."""

    def __init__(
        self,
        window_handle: int,
        command_callback: Callable[[str], None],
    ) -> None:
        try:
            from winrt.windows.media import (
                MediaPlaybackType,
                MediaPlaybackStatus,
                SystemMediaTransportControlsButton,
            )
            from winrt.windows.media.interop import get_for_window
        except ImportError as error:
            raise RuntimeError(
                "Install the Windows media bindings to enable SMTC controls."
            ) from error

        self._media_playback_type = MediaPlaybackType
        self._playback_status = MediaPlaybackStatus
        self._buttons = SystemMediaTransportControlsButton
        try:
            self._controls = get_for_window(window_handle)
            self._button_pressed_token = self._controls.add_button_pressed(
                self._on_button_pressed
            )
        except (AttributeError, OSError, RuntimeError) as error:
            raise RuntimeError(f"Could not initialize Windows SMTC: {error}") from error
        self._command_callback = command_callback
        self._last_snapshot: tuple[object, ...] | None = None

    def _on_button_pressed(self, _sender: object, event: object) -> None:
        button_commands = {
            self._buttons.PLAY: "play",
            self._buttons.PAUSE: "pause",
            self._buttons.NEXT: "next",
            self._buttons.PREVIOUS: "previous",
        }
        command = button_commands.get(event.button)
        if command is not None:
            self._command_callback(command)

    def update(self, player: object) -> None:
        track = player.current_track
        metadata = player.track_metadata
        snapshot = (
            track,
            metadata.get("title", track.stem if track else ""),
            metadata.get("artist", ""),
            metadata.get("album", ""),
            player.is_playing,
            player.is_paused,
            player.duration,
        )
        if snapshot == self._last_snapshot:
            return
        try:
            self._controls.is_enabled = True
            self._controls.is_play_enabled = track is not None
            self._controls.is_pause_enabled = track is not None
            self._controls.is_next_enabled = bool(player.tracks)
            self._controls.is_previous_enabled = bool(player.tracks)

            self._controls.playback_status = (
                self._playback_status.PLAYING
                if player.is_playing
                else self._playback_status.PAUSED
                if player.is_paused
                else self._playback_status.STOPPED
            )
            updater = self._controls.display_updater
            updater.type = self._media_playback_type.MUSIC
            if track is not None:
                properties = updater.music_properties
                properties.title = snapshot[1]
                properties.artist = snapshot[2]
                properties.album_title = snapshot[3]
            updater.update()
        except (AttributeError, OSError, RuntimeError) as error:
            raise RuntimeError(f"Could not update Windows SMTC: {error}") from error
        self._last_snapshot = snapshot

    def close(self) -> None:
        try:
            self._controls.is_enabled = False
            self._controls.remove_button_pressed(self._button_pressed_token)
        except (AttributeError, OSError, RuntimeError) as error:
            raise RuntimeError(f"Could not stop Windows SMTC: {error}") from error
