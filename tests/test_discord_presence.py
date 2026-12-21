import queue
import sys
import threading
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from tmusic.discord_presence import DiscordPresence


class DiscordPresenceTests(unittest.TestCase):
    def test_publishes_playback_updates_and_clears_when_stopped(self) -> None:
        updates: queue.Queue[object] = queue.Queue()
        connected = threading.Event()
        closed = threading.Event()

        class FakePresence:
            def __init__(self, client_id: str) -> None:
                self.client_id = client_id

            def connect(self) -> None:
                connected.set()

            def update(self, **activity: object) -> None:
                updates.put(activity)

            def clear(self) -> None:
                updates.put("cleared")

            def close(self) -> None:
                closed.set()

        pypresence = ModuleType("pypresence")
        pypresence.ActivityType = SimpleNamespace(LISTENING="listening")
        pypresence.Presence = FakePresence
        exceptions = ModuleType("pypresence.exceptions")
        exceptions.PyPresenceException = type("PyPresenceException", (Exception,), {})
        with patch.dict(
            sys.modules,
            {"pypresence": pypresence, "pypresence.exceptions": exceptions},
        ):
            errors: list[str] = []
            presence = DiscordPresence("123456", errors.append)
            player = SimpleNamespace(
                current_track=Path("/music/song.mp3"),
                track_metadata={"title": "A song", "artist": "An artist"},
                is_playing=True,
                is_paused=False,
                position=12.0,
            )
            presence.update(player)
            self.assertTrue(connected.wait(1))
            playing = updates.get(timeout=1)

            player.is_playing = False
            player.is_paused = True
            presence.update(player)
            paused = updates.get(timeout=1)

            player.current_track = None
            presence.update(player)
            cleared = updates.get(timeout=1)
            presence.close()

        self.assertEqual(playing["activity_type"], "listening")
        self.assertEqual(playing["details"], "A song")
        self.assertEqual(playing["state"], "An artist")
        self.assertEqual(paused["state"], "Paused • An artist")
        self.assertIsNone(paused["start"])
        self.assertEqual(cleared, "cleared")
        self.assertTrue(closed.wait(1))
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
