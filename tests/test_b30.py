import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import nonebot
import pytest


@pytest.fixture(scope="module")
def md():
    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init()
    assert nonebot.load_plugin("nonebot_plugin_md")
    from nonebot_plugin_md import b30

    return b30


def play(uid="a", level=0, acc=95, score=100, role=0):
    return {
        "uid": uid,
        "difficulty": level,
        "acc": acc,
        "score": score,
        "character_uid": role,
        "elfin_uid": role,
    }


SONG = {
    "difficulty": ["9", "9"],
    "diffdiff": [9.1, 9.2],
    "cover": "sample",
    "name": "A & B",
}
CE = {
    "c": {"ChineseS": ["凛·兔女郎", "玛莉嘉·小恶魔"]},
    "e": {"ChineseS": ["莉莉丝", "喵斯"]},
}


def test_best_run_keeps_loadout(md):
    plays = [
        play(),
        play(acc=99, score=200),
        play(acc=99, score=250, role=1),
        play(level=1),
    ]
    songs = asyncio.run(md.parse_songs(plays, CE, {"a": SONG}))
    assert len(songs) == 2
    assert (songs[1]["score"], songs[1]["role"], songs[1]["pat"]) == (
        "250",
        "玛莉嘉·小恶魔",
        "喵斯",
    )
    assert songs[1]["ptt"] == pytest.approx(9.1 * 0.99)


def test_rank_limit(md):
    tracks = {str(i): SONG for i in range(35)}
    plays = [{}, play("0", level=-1)] + [play(str(i), acc=60 + i) for i in range(35)] + [
        play(level=-1),
        play("0", level=5),
    ]
    result = asyncio.run(md.parse_songs(plays, CE, tracks))
    assert list(result) == list(range(1, 31))
    assert result[1]["uid"] == "34"
    assert result[30]["uid"] == "5"


def test_missing_role(md):
    for uid in (-1, None, "?", 100):
        assert md.ce_name(CE, "c", uid) == "未知"


def test_local_portrait_cache(md, tmp_path):
    from nonebot_plugin_md.artwork import prepare_artwork

    path = tmp_path / "portraits"
    path.mkdir()
    (path / "喵斯.png").write_bytes(
        (Path(md.__file__).parent / "template" / "best30.png").read_bytes(),
    )
    songs = {1: {"pic": "", "role": "未知", "pat": "喵斯"}}
    with patch("aiohttp.ClientSession.get", side_effect=AssertionError):
        result = asyncio.run(prepare_artwork(songs, tmp_path, True))
        assert result["喵斯"].startswith("data:image/png;base64,")
        (path / "喵斯.png").write_bytes(b"broken")
        assert not asyncio.run(prepare_artwork(songs, tmp_path, False))


def test_offline_render(md, tmp_path, monkeypatch):
    monkeypatch.setattr(md, "data_path", tmp_path)
    monkeypatch.setattr(md.repo, "get_musics", AsyncMock(return_value={"a": SONG}))
    player = {"plays": [play()], "user": {"nickname": "测 & 试 <long>" * 8}, "rl": 10.1}
    monkeypatch.setattr(md, "fetch_json", AsyncMock(side_effect=[player, CE]))
    with patch("aiohttp.ClientSession.get", side_effect=asyncio.TimeoutError):
        png = asyncio.run(md.b30("demo"))
    assert png.startswith(b"\x89PNG")
    assert int.from_bytes(png[16:20], "big") == 1260
    assert int.from_bytes(png[20:24], "big") > 700


def test_empty(md, monkeypatch):
    monkeypatch.setattr(md.repo, "get_musics", AsyncMock(return_value={}))
    monkeypatch.setattr(md, "fetch_json", AsyncMock(side_effect=[{"plays": []}, {}]))
    assert "暂无" in asyncio.run(md.b30("demo"))


def test_profile(md, tmp_path, monkeypatch):
    monkeypatch.setattr(md, "data_path", tmp_path)
    monkeypatch.setattr(md.repo, "get_musics", AsyncMock(return_value={"a": SONG}))
    monkeypatch.setattr(md.repo, "get_players", AsyncMock(return_value={"1": ["abc","123"]}))
    p={"plays":[play()],"rl":10.1}
    monkeypatch.setattr(md, "fetch_json", AsyncMock(side_effect=[p,CE]*4))
    assert "95.00%" in asyncio.run(md.mdbot("1","档案"))
    p["plays"][0]["acc"]=99
    for _ in range(2):
        assert "+4.00" in asyncio.run(md.mdbot("1","对比"))
    assert "99.00%" in asyncio.run(md.mdbot("1","单曲 A & B"))
