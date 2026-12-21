"""Install stable downloader releases separately, validate, then switch atomically."""

import fcntl
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.request import urlopen
import venv


PROJECT = Path(__file__).resolve().parent
ROOT = Path.home() / ".local/share/capri-anthem/extractor"
logger = logging.getLogger("capri-anthem.updater")


def latest_versions():
    versions = {}
    for package in ("yt-dlp", "yt-dlp-ejs"):
        with urlopen(f"https://pypi.org/pypi/{package}/json", timeout=20) as response:
            version = json.load(response)["info"]["version"]
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise ValueError(f"No stable release for {package}")
        versions[package] = version
    return versions


def run(arguments, *, timeout=60):
    result = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, timeout=timeout)
    if result.returncode:
        # Do not persist downloader output, which can contain signed media URLs.
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(arguments[:3])}")
    return result.stdout.strip()


def installed_versions(python):
    return json.loads(run([
        str(python), "-c",
        "import json; from importlib.metadata import version; "
        "print(json.dumps({p:version(p) for p in ('yt-dlp','yt-dlp-ejs')}))",
    ]))


def build_release(candidate, versions):
    venv.EnvBuilder(with_pip=True).create(candidate)
    python = str(candidate / "bin/python")
    run([python, "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
         "--no-input", "--index-url", "https://pypi.org/simple", "--retries", "2",
         "--timeout", "20", f"yt-dlp[default]=={versions['yt-dlp']}",
         f"yt-dlp-ejs=={versions['yt-dlp-ejs']}"], timeout=300)
    run([python, "-m", "pip", "check"])


def validate_release(candidate, project):
    python = str(candidate / "bin/python")
    with tempfile.TemporaryDirectory(prefix="anthem-update-check-") as folder:
        audio = run([
            python, "-m", "yt_dlp", "--ignore-config", "--no-warnings",
            "--no-playlist", "--force-ipv4", "--socket-timeout", "15",
            "--retries", "0", "--extractor-retries", "0", "--fragment-retries", "0",
            "--js-runtimes", f"deno:{project / 'bin/deno'}",
            "--format", "bestaudio/best", "--no-progress",
            "--output", str(Path(folder) / "test.%(ext)s"), "--print", "after_move:filepath",
            "--", "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        ], timeout=90)
        if "audio" not in run([
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=codec_type", "-of", "csv=p=0", audio,
        ]):
            raise RuntimeError("Downloaded file contains no audio")


def replace_link(link, target):
    temporary = link.with_name(link.name + ".next")
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    os.replace(temporary, link)


def remove_old_releases(root):
    protected = {(root / name).resolve() for name in ("current", "previous")}
    versions = root / "versions"
    for candidate in versions.iterdir():
        if (candidate.is_dir() and not candidate.is_symlink()
                and candidate.resolve().parent == versions.resolve()
                and candidate.resolve() not in protected
                and time.time() - candidate.stat().st_mtime > 86400):
            shutil.rmtree(candidate)


def update(root=ROOT, project=PROJECT):
    versions = latest_versions()
    current = root / "current"
    if (current / "bin/python").is_file() and installed_versions(current / "bin/python") == versions:
        logger.info("Already current: %s", versions)
        remove_old_releases(root)
        return False
    releases = root / "versions"
    releases.mkdir(parents=True, exist_ok=True)
    candidate = Path(tempfile.mkdtemp(prefix="release-", dir=releases))
    try:
        logger.info("Preparing %s", versions)
        build_release(candidate, versions)
        if installed_versions(candidate / "bin/python") != versions:
            raise RuntimeError("Installed package versions do not match")
        validate_release(candidate, project)
        if current.is_symlink():
            replace_link(root / "previous", current.resolve())
        replace_link(current, candidate)
    except BaseException:
        if current.resolve() != candidate:
            shutil.rmtree(candidate)
        raise
    logger.info("Activated %s", versions)
    remove_old_releases(root)
    return True


def main():
    state = Path.home() / ".local/state/capri-anthem"
    state.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(),
                                  logging.FileHandler(state / "updater.log", encoding="utf-8")])
    with (state / "updater.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        try:
            update()
        except Exception as error:
            logger.error("Update rejected, current release retained: %s", error)
            raise SystemExit(1)


if __name__ == "__main__":
    main()
