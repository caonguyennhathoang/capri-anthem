"""Keep Pillow, fonts and image buffers out of the Discord listener."""

import base64
import json
import subprocess
import sys

from rank_titles import RankTitle


def listening_time(milliseconds):
    seconds = max(0, milliseconds) // 1000
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} giờ {minutes:02d} phút"
    return f"{minutes} phút {seconds:02d} giây"


def render_card(**request):
    if "profile" in request:
        profile = request["profile"]
        avatar = profile["avatar"]
        if avatar:
            request["profile"] = dict(profile, avatar=base64.b64encode(avatar).decode("ascii"))
    data = json.dumps(request, default=vars).encode()
    return subprocess.run(
        [sys.executable, __file__], input=data, stdout=subprocess.PIPE,
        timeout=20, check=True,
    ).stdout


def draw(request):
    if "profile" in request:
        from rank_card import render_rank_card

        profile = request["profile"]
        if profile["avatar"]:
            profile["avatar"] = base64.b64decode(profile["avatar"])
        title = request["title"]
        return render_rank_card(**profile, title=RankTitle(**title) if title else None)

    from leaderboard_card import render_leaderboard

    rows = [(*fields, RankTitle(**title) if title else None)
            for *fields, title in request["chart"]]
    return render_leaderboard(request["server"], rows)


if __name__ == "__main__":
    sys.stdout.buffer.write(draw(json.load(sys.stdin.buffer)))
