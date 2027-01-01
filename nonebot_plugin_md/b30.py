import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Union

import aiohttp
from fuzzywuzzy import fuzz, process
from nonebot import require
from nonebot.log import logger

require("nonebot_plugin_htmlkit")

from nonebot_plugin_htmlkit import template_to_pic as t2p  # noqa: E402

from .artwork import prepare_artwork
from .config import config
from .message import (
    albums_url,
    ce_url,
    dif_url,
    help_message,
    player_api_url,
)
from .model import SongInfo
from .utils import (
    bindname,
    binduid,
    name2uid,
    repo,
    uid2name,
    unbind,
    url_to_msg,
)

data_path = Path("data/md_data")


async def fetch_json(url: str):
    """通过 aiohttp 获取 JSON 数据"""
    try:
        async with (
            aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session,
            session.get(url) as resp,
        ):
            if resp.status == 200:
                return await resp.json()
    except Exception as e:
        logger.warning(f"请求 {url} 失败: {e}")
    return None


def ce_name(ce_data: dict, group: str, idx) -> str:
    """把 character_uid / elfin_uid 映射为中文名"""
    try:
        names = ce_data.get(group, {}).get("ChineseS", [])
        index = int(idx)
        return names[index] if 0 <= index < len(names) else "未知"
    except (ValueError, TypeError, IndexError):
        return "未知"


async def b30(md_uid: str, mode: str = "", *, record: bool = False) -> Union[bytes, str]:
    if not md_uid:
        return "无效的玩家UID"
    player_data, ce_data = await asyncio.gather(
        fetch_json(player_api_url + md_uid),
        fetch_json(ce_url),
    )
    if not player_data:
        return "无法获取玩家数据"

    songs = await parse_songs(
        player_data.get("plays", []),
        ce_data or {},
        await repo.get_musics(),
        full=mode.startswith("单曲"),
    )
    if not songs:
        return "暂无可展示的成绩，请确认有游玩记录并使用 /md update 更新曲库"
    overall_ptt = player_data.get("rl") or 0
    if mode.startswith("单曲"):
        keyword = mode[2:].strip().casefold()
        if not keyword:
            return "用法：md 单曲 歌名"
        found = [s for s in songs.values() if keyword in s["name"].casefold()]
        return "\n".join(f"{s['name']} [{s['dif']}] · {s['score']} 分 · {s['acc']:.2%} · {s['ptt']:.3f}\n角色 {s['role']}　精灵 {s['pat']}" for s in found[:8]) or "未找到对应游玩记录"
    if record:
        from .profile import snapshot
        try:
            text = await asyncio.to_thread(snapshot, data_path, str(md_uid), float(overall_ptt), songs, mode)
        except Exception as exc:
            logger.warning(f"成绩存档失败 {type(exc).__name__}")
            if mode:
                return "成绩存档不可用，请检查数据目录"
        else:
            if mode:
                return text
    portraits = await prepare_artwork(songs, data_path, config.md_download_portraits)
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return await t2p(
        template_path=Path(__file__).parent / "template",
        template_name="b30.html",
        templates={
            "songs": songs,
            "portraits": portraits,
            "player_name": player_data.get("user", {}).get("nickname")
            or await uid2name(md_uid)
            or str(md_uid),
            "overall_ptt": f"{overall_ptt:.3f}",
            "current_time": current_time,
        },
        max_width=1260,
        dpi=144.0,
    )


async def parse_songs(
    plays: list,
    ce_data: dict,
    music_data: dict,
    *, full: bool = False,
) -> Dict[int, SongInfo]:
    songs = {}
    for i, play in enumerate(plays, 1):
        try:
            song_uid = play["uid"]
            song_dif = play["difficulty"]
            if song_uid not in music_data:
                continue

            music = music_data[song_uid]
            if (
                not isinstance(song_dif, int)
                or song_dif < 0
                or song_dif >= len(music["diffdiff"])
            ):
                continue
            diff = music["diffdiff"][song_dif]
            acc = play["acc"] / 100

            song_info: SongInfo = {
                "uid": song_uid,
                "chart": song_dif,
                "dif": music["difficulty"][song_dif],
                "acc": acc,
                "ptt": diff * acc,
                "diffdiff": diff,
                "name": music["name"],
                # /albums 只给 cover 名（无 hash），官方静态站 /covers/{cover}.webp 可直接访问
                "pic": f"https://musedash.moe/covers/{music['cover']}.webp",
                "score": str(int(play["score"])),
                "role": ce_name(ce_data, "c", play.get("character_uid")),
                "pat": ce_name(ce_data, "e", play.get("elfin_uid")),
            }
            # 同一显示等级可能有多个谱面，使用原始难度索引区分。
            key = (song_uid, song_dif)
            old = songs.get(key)
            if old is None or (acc, int(play["score"])) > (
                old["acc"],
                int(old["score"]),
            ):
                songs[key] = song_info

        except Exception as e:
            logger.warning(f"解析歌曲 {i} 失败: {e}")
            continue

    # 按PTT降序排序并取前30
    best = sorted(songs.values(), key=lambda song: song["ptt"], reverse=True)
    if not full:
        best = best[:30]
    return dict(enumerate(best, 1))


async def update_musics() -> bool:
    try:
        await asyncio.to_thread(data_path.mkdir, parents=True, exist_ok=True)

        dif_response, albums_response = await asyncio.gather(
            url_to_msg(dif_url),
            url_to_msg(albums_url),
        )

        musics = {}
        for album in json.loads(albums_response).values():
            for uid, music in album.get("music", {}).items():
                musics[uid] = music
                musics[uid]["diffdiff"] = [0.0] * 5

        for entry in json.loads(dif_response):
            musics[entry[0]]["diffdiff"][entry[1]] = entry[4]

        # 难度等级不固定（曾出现 "L" 等新等级），改为按需动态创建，避免 KeyError
        level_dif = {str(i): {} for i in range(1, 13)}
        level_dif.update({"?": {}, "¿": {}})

        chart_id = 1
        for _, music in musics.items():
            for i, diff in enumerate(music["difficulty"]):
                if diff != "0":
                    level_dif.setdefault(diff, {})[chart_id] = {
                        "name": music["name"],
                        "dif": music["diffdiff"][i],
                    }
                    chart_id += 1

        save_tasks = [
            repo.save_musics(musics),
            repo.save_dif_data(
                {
                    level: "Lv.{}\n{}".format(
                        level,
                        "\n".join(
                            f"{s['name']}({s['dif']:.2f})"
                            for s in sorted(
                                songs.values(),
                                key=lambda x: x["dif"],
                                reverse=True,
                            )
                        ),
                    )
                    for level, songs in level_dif.items()
                },
            ),
            repo.save_music_names([m["name"] for m in musics.values()]),
        ]

        await asyncio.gather(*save_tasks)

    except Exception as e:
        logger.error(f"Music data update failed: {e}")
        return False
    return True


async def mdbot(qq: str, message: str) -> str:
    message_chars = message.strip().split()
    if not message_chars:
        return help_message

    cmd = message_chars[0].lower()

    command_handlers = {
        "帮助": lambda: help_message,
        "help": lambda: help_message,
        "更新": lambda: update_musics_wrapper(),
        "update": lambda: update_musics_wrapper(),
        "绑定": lambda: bind_wrapper(qq, message_chars),
        "bindname": lambda: bind_wrapper(qq, message_chars),
        "绑定uid": lambda: bind_uid_wrapper(qq, message_chars),
        "binduid": lambda: bind_uid_wrapper(qq, message_chars),
        "解绑": lambda: unbind_wrapper(qq),
        "unbind": lambda: unbind_wrapper(qq),
        "b30": lambda: b30_wrapper(qq),
        "档案": lambda: b30_wrapper(qq,"档案"),
        "对比": lambda: b30_wrapper(qq,"对比"),
        "单曲": lambda: b30_wrapper(qq," ".join(message_chars)),
        "b30name": lambda: b30_name_wrapper(message_chars),
        "dif": lambda: dif_wrapper(message_chars),
        "song": lambda: song_info_wrapper(message_chars),
        "test": lambda: "欸嘿！",
    }

    handler = command_handlers.get(cmd, lambda: "您可真会玩!试试/md help")
    # handler 既有异步函数也有返回纯字符串的同步 lambda，统一处理
    result = handler()
    if asyncio.iscoroutine(result):
        result = await result
    return result


async def update_musics_wrapper() -> str:
    success = await update_musics()
    return "更新完了" if success else "更新失败"


async def bind_wrapper(qq: str, message_chars: list) -> str:
    if len(message_chars) < 2:
        return "请输入要绑定的名称"
    success, name = await bindname(qq, message_chars[1], repo)
    return f"就你小子叫{name}({qq})啊！" if success else "找不到捏，试试用uid绑定"


async def bind_uid_wrapper(qq: str, message_chars: list) -> str:
    if len(message_chars) < 2:
        return "请输入要绑定的UID"
    success, name = await binduid(qq, message_chars[1], repo)
    return f"就你小子叫{name}({qq})啊！" if success else "你这uid有问题啊"


async def unbind_wrapper(qq: str) -> str:
    success, name = await unbind(qq, repo)
    return (
        f"呜呜呜{name}({qq})再见了" if success else "找不到捏，可能是没绑，试试/md help"
    )


async def b30_wrapper(qq: str, mode: str = "") -> str:
    player_data = await repo.get_players()
    if qq not in player_data:
        return "找不到捏，可能是没绑，试试/md help"
    return await b30(player_data[qq][1], mode, record=True)


async def b30_name_wrapper(message_chars: list) -> str:
    if len(message_chars) < 2:
        return "请输入玩家名称"
    _md_name, md_uid, _ = await name2uid(message_chars[1])
    return await b30(md_uid) if md_uid else "找不到该玩家"


async def dif_wrapper(message_chars: list) -> str:
    if len(message_chars) < 2:
        return "请输入难度等级"
    dif_data = await repo.get_dif_data()
    return dif_data.get(message_chars[1], "您玩的真的是暮色大师吗")


async def song_info_wrapper(message_chars: list) -> str:
    if len(message_chars) < 2:
        return "请输入歌曲名称"
    return await song_info(" ".join(message_chars[1:]))


async def song_info(name: str) -> str:
    try:
        musics_names = await repo.get_music_names()
        musics_data = await repo.get_musics()

        close_name = process.extractOne(
            name,
            musics_names,
            scorer=fuzz.token_sort_ratio,
        )
        if not close_name:
            return "找不到捏，再好好想想"

        for _, music in musics_data.items():
            if music["name"] == close_name[0]:
                return build_song_info_message(music)

    except Exception as e:
        logger.error(f"Song info query failed: {e}")
        return "获取歌曲信息失败"
    return "歌曲数据不完整"


def build_song_info_message(music: dict) -> str:
    message = [music["name"]]
    message.append(f"作者:{music.get('author', '未知')}")
    message.append(f"bpm:{music.get('bpm', '未知')}")

    difficulty_names = ["萌新", "高手", "大触", "里谱"]
    difficulties = []
    for i, diff in enumerate(music["difficulty"]):
        if diff != "0":
            label = difficulty_names[i] if i < len(difficulty_names) else f"难度{i + 1}"
            difficulties.append(
                f"{label}:{diff}({music['diffdiff'][i]:.2f})",
            )

    if difficulties:
        message.append("难度:\n" + "\n".join(difficulties))

    designers = [d for d in music.get("levelDesigner", []) if d]
    if designers:
        message.append("谱师:\n" + "\n".join(designers))

    return "\n".join(message)
