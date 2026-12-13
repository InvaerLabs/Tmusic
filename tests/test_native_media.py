import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

from tmusic.platforms.macos_nowplaying import MacOSNowPlaying
from tmusic.platforms.windows_smtc import WindowsSMTC


class WindowsSMTCTests(unittest.TestCase):
    def test_publishes_track_state_and_routes_transport_buttons(self) -> None:
        buttons = SimpleNamespace(
            PLAY="play",
            PAUSE="pause",
            NEXT="next",
            PREVIOUS="previous",
        )
        controls = SimpleNamespace(
            display_updater=SimpleNamespace(
                music_properties=SimpleNamespace(),
                update=MagicMock(),
            ),
            add_button_pressed=MagicMock(return_value="token"),
            remove_button_pressed=MagicMock(),
        )
        media = SimpleNamespace(
            MediaPlaybackType=SimpleNamespace(MUSIC="music"),
            SystemMediaTransportControlsButton=buttons,
            MediaPlaybackStatus=SimpleNamespace(
                PLAYING="playing",
                PAUSED="paused",
                STOPPED="stopped",
            ),
        )
        interop = SimpleNamespace(get_for_window=MagicMock(return_value=controls))
        winrt = ModuleType("winrt")
        winrt.__path__ = []
        windows = ModuleType("winrt.windows")
        windows.__path__ = []
        with patch.dict(
            sys.modules,
            {
                "winrt": winrt,
                "winrt.windows": windows,
                "winrt.windows.media": media,
                "winrt.windows.media.interop": interop,
            },
        ):
            commands: list[str] = []
            service = WindowsSMTC(123, commands.append)
            player = SimpleNamespace(
                current_track=Path("/music/song.mp3"),
                track_metadata={"title": "Title", "artist": "Artist", "album": "Album"},
                is_playing=True,
                is_paused=False,
                duration=120.0,
                tracks=[Path("/music/song.mp3")],
            )
            service.update(player)
            controls.add_button_pressed.call_args.args[0](
                controls, SimpleNamespace(button="next")
            )

        self.assertEqual(controls.display_updater.music_properties.title, "Title")
        self.assertEqual(controls.display_updater.music_properties.artist, "Artist")
        self.assertEqual(controls.playback_status, "playing")
        self.assertEqual(commands, ["next"])
        interop.get_for_window.assert_called_once_with(123)


class MacOSNowPlayingTests(unittest.TestCase):
    def test_publishes_now_playing_info_and_routes_remote_commands(self) -> None:
        center = SimpleNamespace(
            setNowPlayingInfo_=MagicMock(),
            setPlaybackState_=MagicMock(),
        )
        commands_by_name = {}

        class RemoteCommand:
            def addTargetWithHandler_(self, handler):
                self.handler = handler
                return object()

            def removeTarget_(self, _target):
                return None

        command_center = SimpleNamespace()
        for name in (
            "playCommand",
            "pauseCommand",
            "togglePlayPauseCommand",
            "nextTrackCommand",
            "previousTrackCommand",
        ):
            command = RemoteCommand()
            commands_by_name[name] = command
            setattr(command_center, name, lambda command=command: command)
        media_player = SimpleNamespace(
            MPNowPlayingInfoCenter=SimpleNamespace(
                defaultCenter=MagicMock(return_value=center)
            ),
            MPRemoteCommandCenter=SimpleNamespace(
                sharedCommandCenter=MagicMock(return_value=command_center)
            ),
            MPRemoteCommandHandlerStatusSuccess=1,
            MPNowPlayingPlaybackStatePlaying=1,
            MPNowPlayingPlaybackStatePaused=2,
            MPNowPlayingPlaybackStateStopped=0,
            MPMediaItemPropertyTitle="title",
            MPMediaItemPropertyArtist="artist",
            MPMediaItemPropertyAlbumTitle="album",
            MPMediaItemPropertyPlaybackDuration="duration",
            MPNowPlayingInfoPropertyElapsedPlaybackTime="elapsed",
            MPNowPlayingInfoPropertyPlaybackRate="rate",
        )
        with patch.dict(sys.modules, {"MediaPlayer": media_player}):
            callbacks: list[str] = []
            service = MacOSNowPlaying(callbacks.append)
            player = SimpleNamespace(
                current_track=Path("/music/song.mp3"),
                track_metadata={"title": "Title", "artist": "Artist", "album": "Album"},
                duration=120.0,
                position=8.0,
                is_playing=True,
                is_paused=False,
            )
            service.update(player)
            status = commands_by_name["nextTrackCommand"].handler(None)

        now_playing = center.setNowPlayingInfo_.call_args.args[0]
        self.assertEqual(now_playing["title"], "Title")
        self.assertEqual(now_playing["artist"], "Artist")
        self.assertEqual(now_playing["duration"], 120.0)
        self.assertEqual(now_playing["elapsed"], 8)
        center.setPlaybackState_.assert_called_once_with(1)
        self.assertEqual(status, 1)
        self.assertEqual(callbacks, ["next"])


if __name__ == "__main__":
    unittest.main()
