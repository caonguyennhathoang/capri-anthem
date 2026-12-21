import asyncio
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from music import extract, MusicError, RetryableExtractionError


def process(code=0, stdout=b'{"id":"example"}', stderr=b""):
    return SimpleNamespace(returncode=code, communicate=AsyncMock(return_value=(stdout, stderr)))


class ExtractionTests(unittest.IsolatedAsyncioTestCase):
    async def test_download_uses_managed_release_interpreter(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            release = root / "versions/release"
            (release / "bin").mkdir(parents=True)
            (release / "bin/python").touch()
            (root / "current").symlink_to(release)
            with patch("music.EXTRACTOR_ROOT", root), \
                    patch("music.asyncio.create_subprocess_exec", AsyncMock(return_value=process())) as spawn:
                await extract("track")
            self.assertEqual(spawn.call_args.args[0], str(release / "bin/python"))

    async def test_transient_download_failure_retries_same_track_and_overwrites_partial_file(self):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / "audio.webm"
            audio.write_bytes(b"audio")
            failed = process(1, stderr=b"HTTP Error 403: Forbidden")
            succeeded = process(stdout=str(audio).encode())
            with patch("music.asyncio.create_subprocess_exec", AsyncMock(side_effect=[failed, succeeded])) as spawn, \
                    patch("music.asyncio.sleep", AsyncMock()) as sleep:
                result = await extract("same-track", destination=Path(folder) / "audio.%(ext)s")
            self.assertEqual(result, str(audio))
            self.assertEqual(spawn.await_count, 2)
            for call in spawn.call_args_list:
                self.assertEqual(call.args[-1], "same-track")
                self.assertIn("--force-overwrites", call.args)
            sleep.assert_awaited_once_with(1)

    async def test_repeated_failure_stops_after_two_attempts(self):
        with patch("music.asyncio.create_subprocess_exec", AsyncMock(return_value=process(1))) as spawn, \
                patch("music.asyncio.sleep", AsyncMock()):
            with self.assertRaises(RetryableExtractionError):
                await extract("track")
        self.assertEqual(spawn.await_count, 2)

    async def test_restricted_video_does_not_retry(self):
        for message in (b"Sign in to confirm you're not a bot", b"Private video"):
            with self.subTest(message=message), \
                    patch("music.asyncio.create_subprocess_exec", AsyncMock(return_value=process(1, stderr=message))) as spawn:
                with self.assertRaises(MusicError):
                    await extract("track")
                self.assertEqual(spawn.await_count, 1)

    async def test_malformed_search_response_retries(self):
        with patch("music.asyncio.create_subprocess_exec", AsyncMock(side_effect=[
                process(stdout=b"invalid"), process(stdout=b'{"entries": []}')])) as spawn, \
                patch("music.asyncio.sleep", AsyncMock()):
            self.assertEqual(await extract("query", search=True), {"entries": []})
        self.assertEqual(spawn.await_count, 2)

    async def test_timeout_kills_process_before_retry(self):
        failed = process()
        failed.pid = 12345
        failed.returncode = None
        failed.communicate.side_effect = TimeoutError
        failed.wait = AsyncMock()
        with patch("music.asyncio.create_subprocess_exec", AsyncMock(side_effect=[failed, process()])), \
                patch("music.os.killpg") as kill, patch("music.asyncio.sleep", AsyncMock()):
            self.assertEqual(await extract("track"), {"id": "example"})
        kill.assert_called_once()
        failed.wait.assert_awaited_once()

    async def test_cancel_kills_process_without_retry(self):
        failed = process()
        failed.pid = 12345
        failed.returncode = None
        failed.communicate.side_effect = asyncio.CancelledError
        failed.wait = AsyncMock()
        with patch("music.asyncio.create_subprocess_exec", AsyncMock(return_value=failed)) as spawn, \
                patch("music.os.killpg") as kill:
            with self.assertRaises(asyncio.CancelledError):
                await extract("track")
        self.assertEqual(spawn.await_count, 1)
        kill.assert_called_once()
        failed.wait.assert_awaited_once()
