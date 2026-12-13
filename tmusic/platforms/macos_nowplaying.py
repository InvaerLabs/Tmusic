from __future__ import annotations

from collections.abc import Callable


class MacOSNowPlaying:
    """Publish Now Playing metadata and route remote commands on macOS."""

    def __init__(self, command_callback: Callable[[str], None]) -> None:
        try:
            import MediaPlayer
        except ImportError as error:
            raise RuntimeError(
                "Install PyObjC's MediaPlayer framework to enable Now Playing."
            ) from error

        self._media_player = MediaPlayer
        self._command_callback = command_callback
        self._center = MediaPlayer.MPNowPlayingInfoCenter.defaultCenter()
        self._command_center = MediaPlayer.MPRemoteCommandCenter.sharedCommandCenter()
        self._targets: list[tuple[object, object]] = []
        self._last_snapshot: tuple[object, ...] | None = None

        commands = (
            ("playCommand", "play"),
            ("pauseCommand", "pause"),
            ("togglePlayPauseCommand", "toggle"),
            ("nextTrackCommand", "next"),
            ("previousTrackCommand", "previous"),
        )
        for command_name, action in commands:
            command = getattr(self._command_center, command_name)()
            target = command.addTargetWithHandler_(
                lambda _event, action=action: self._handle_command(action)
            )
            self._targets.append((command, target))

    def _handle_command(self, action: str) -> int:
        self._command_callback(action)
        return self._media_player.MPRemoteCommandHandlerStatusSuccess

    def update(self, player: object) -> None:
        track = player.current_track
        metadata = player.track_metadata
        snapshot = (
            track,
            metadata.get("title", track.stem if track else ""),
            metadata.get("artist", ""),
            metadata.get("album", ""),
            player.duration,
            round(player.position),
            player.is_playing,
            player.is_paused,
        )
        if snapshot == self._last_snapshot:
            return

        media_player = self._media_player
        status = (
            media_player.MPNowPlayingPlaybackStatePlaying
            if player.is_playing
            else media_player.MPNowPlayingPlaybackStatePaused
            if player.is_paused
            else media_player.MPNowPlayingPlaybackStateStopped
        )
        if track is None:
            self._center.setNowPlayingInfo_(None)
        else:
            info = {
                media_player.MPMediaItemPropertyTitle: snapshot[1],
                media_player.MPMediaItemPropertyArtist: snapshot[2],
                media_player.MPMediaItemPropertyAlbumTitle: snapshot[3],
                media_player.MPNowPlayingInfoPropertyElapsedPlaybackTime: snapshot[5],
                media_player.MPNowPlayingInfoPropertyPlaybackRate: (
                    1.0 if player.is_playing else 0.0
                ),
            }
            if player.duration is not None:
                info[media_player.MPMediaItemPropertyPlaybackDuration] = player.duration
            self._center.setNowPlayingInfo_(info)
        self._center.setPlaybackState_(status)
        self._last_snapshot = snapshot

    def close(self) -> None:
        for command, target in self._targets:
            command.removeTarget_(target)
        self._targets.clear()
        self._center.setNowPlayingInfo_(None)
        self._center.setPlaybackState_(
            self._media_player.MPNowPlayingPlaybackStateStopped
        )
