from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable


class DiscordPresence:
    """Keep Discord Rich Presence synchronized without blocking the UI thread."""

    _RECONNECT_DELAY = 10.0
    _SEEK_THRESHOLD = 5.0

    def __init__(
        self,
        client_id: str,
        on_error: Callable[[str], None],
    ) -> None:
        self._client_id = client_id
        self._on_error = on_error
        self._updates: queue.Queue[tuple[str, str, int | None] | None] = queue.Queue(
            maxsize=1
        )
        self._closed = threading.Event()
        self._last_identity: tuple[object, ...] | None = None
        self._last_activity: tuple[str, str, int | None] | None = None
        self._start_timestamp: int | None = None
        self._reported_error = False
        self._thread = threading.Thread(
            target=self._run,
            name="tmusic-discord-presence",
            daemon=True,
        )
        self._thread.start()

    def update(self, player: object) -> None:
        track = player.current_track
        if track is None or not (player.is_playing or player.is_paused):
            self._last_identity = None
            self._start_timestamp = None
            activity = None
        else:
            metadata = player.track_metadata
            title = metadata.get("title", track.stem).strip()[:128]
            artist = metadata.get("artist", "").strip()[:128]
            identity = (track, title, artist, player.is_playing, player.is_paused)
            now = int(time.time())
            if identity != self._last_identity:
                self._start_timestamp = (
                    now - max(0, int(player.position)) if player.is_playing else None
                )
            elif player.is_playing and self._start_timestamp is not None:
                expected_position = now - self._start_timestamp
                if abs(expected_position - player.position) > self._SEEK_THRESHOLD:
                    self._start_timestamp = now - max(0, int(player.position))
            self._last_identity = identity

            state = (
                f"Paused • {artist}" if artist else "Paused on Tmusic"
            ) if player.is_paused else (artist or "Listening on Tmusic")
            activity = (title, state[:128], self._start_timestamp)

        if activity == self._last_activity:
            return
        self._last_activity = activity
        self._enqueue(activity)

    def close(self) -> None:
        if self._closed.is_set():
            return
        self._closed.set()
        self._enqueue(None)
        self._thread.join(timeout=1.0)

    def _enqueue(self, activity: tuple[str, str, int | None] | None) -> None:
        try:
            self._updates.put_nowait(activity)
        except queue.Full:
            try:
                self._updates.get_nowait()
            except queue.Empty:
                pass
            self._updates.put_nowait(activity)

    def _run(self) -> None:
        from pypresence import ActivityType, Presence
        from pypresence.exceptions import PyPresenceException

        rpc = None
        pending: tuple[str, str, int | None] | None = None
        retry_at = 0.0
        try:
            while not self._closed.is_set():
                try:
                    update = self._updates.get(timeout=0.25)
                except queue.Empty:
                    update = ...
                if update is None:
                    if rpc is not None:
                        try:
                            rpc.clear()
                        except (OSError, PyPresenceException) as error:
                            self._report_error(error)
                            self._close_rpc(rpc)
                            rpc = None
                            retry_at = time.monotonic() + self._RECONNECT_DELAY
                    pending = None
                    continue
                if update is not ...:
                    pending = update
                if pending is None:
                    continue

                if rpc is None:
                    if time.monotonic() < retry_at:
                        continue
                    try:
                        rpc = Presence(self._client_id)
                        rpc.connect()
                        self._reported_error = False
                    except (OSError, PyPresenceException) as error:
                        self._report_error(error)
                        rpc = None
                        retry_at = time.monotonic() + self._RECONNECT_DELAY
                        continue

                title, state, start = pending
                try:
                    rpc.update(
                        activity_type=ActivityType.LISTENING,
                        details=title,
                        state=state,
                        start=start,
                    )
                except (OSError, PyPresenceException) as error:
                    self._report_error(error)
                    self._close_rpc(rpc)
                    rpc = None
                    retry_at = time.monotonic() + self._RECONNECT_DELAY
                pending = None
        finally:
            if rpc is not None:
                self._close_rpc(rpc)

    def _report_error(self, error: Exception) -> None:
        if not self._reported_error:
            self._reported_error = True
            self._on_error(f"Discord Rich Presence unavailable: {error}")

    @staticmethod
    def _close_rpc(rpc: object) -> None:
        from pypresence.exceptions import PyPresenceException

        try:
            rpc.close()
        except (OSError, PyPresenceException):
            pass
