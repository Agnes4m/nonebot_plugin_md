import json
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import quote

import aiofiles
import aiohttp
from lxml import etree
from nonebot.log import logger

from .message import player_url, search_url
from .model import SongInfo

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
}

data_path = Path("data/md_data")


class MusicDataRepository:
    def __init__(self, data_path: Path):
        self.data_path = data_path
        self._musics = None
        self._dif = None
        self._musics_names = None
        self._players = None

    async def get_musics(self) -> dict:
        if self._musics is None:
            self._musics = await self._load_json_file("musics.json")
        return self._musics

    async def get_dif_data(self) -> dict:
        if self._dif is None:
            self._dif = await self._load_json_file("dif.json")
        return self._dif

    async def get_music_names(self) -> list:
        if self._musics_names is None:
            self._musics_names = await self._load_json_file("musics_name.json")
        return self._musics_names or []

    async def get_players(self) -> dict:
        if self._players is None:
            players = await self._load_json_file("players.json")
            if not players:
                # 兼容旧版本：绑定关系曾写入 musics.json，这里一次性迁移到独立文件
                musics = await self.get_musics()
                migrated = {
                    key: value
                    for key, value in musics.items()
                    if isinstance(value, list) and len(value) >= 2
                }
                if migrated:
                    await self.save_players(migrated)
                    clean_musics = {
                        key: value
                        for key, value in musics.items()
                        if key not in migrated
                    }
                    await self.save_musics(clean_musics)
                    players = migrated
            self._players = players
        return self._players

    async def save_musics(self, data: dict) -> bool:
        success = await self._save_json_file("musics.json", data)
        if success:
            self._musics = data
        return success

    async def save_dif_data(self, data: dict) -> bool:
        success = await self._save_json_file("dif.json", data)
        if success:
            self._dif = data
        return success

    async def save_music_names(self, data: list) -> bool:
        success = await self._save_json_file("musics_name.json", data)
        if success:
            self._musics_names = data
        return success

    async def save_players(self, data: dict) -> bool:
        success = await self._save_json_file("players.json", data)
        if success:
            self._players = data
        return success

    async def _load_json_file(self, filename: str) -> dict:
        try:
            async with aiofiles.open(
                self.data_path.joinpath(filename),
                mode="r",
                encoding="utf-8",
            ) as f:
                return json.loads(await f.read())
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse {filename}: {e}")
            return {}

    async def _save_json_file(self, filename: str, data: dict) -> bool:
        try:
            async with aiofiles.open(
                self.data_path.joinpath(filename),
                mode="w",
                encoding="utf-8",
            ) as f:
                await f.write(json.dumps(data, ensure_ascii=False, indent=4))

        except Exception as e:
            logger.error(f"Failed to save {filename}: {e}")
            return False
        return True


repo = MusicDataRepository(data_path)


async def url_to_byte(url: str):
    """获取URL数据的字节流"""

    async with (
        aiohttp.ClientSession() as session,
        session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=600)) as response,
    ):
        if response.status == 200:
            return await response.read()
        logger.warning(f"请求失败 {url}: HTTP {response.status}")
        return None


async def url_to_msg(url: str):
    """获取URL数据的字节流"""

    async with (
        aiohttp.ClientSession() as session,
        session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=600)) as response,
    ):
        if response.status == 200:
            return await response.text()
        logger.warning(f"请求失败 {url}: HTTP {response.status}")
        return None


async def level_dif(level: str):
    dif = await load_json_file(data_path.joinpath("dif.json"))
    if level in dif:
        return dif[level]
    return "您玩的真的是暮色大师吗"


async def load_json_file(file_path: Path) -> dict:
    """统一的异步JSON文件读取"""
    try:
        async with aiofiles.open(file_path, mode="r", encoding="utf-8") as f:
            return json.loads(await f.read())
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}


async def save_json_file(file_path: Path, data: dict) -> bool:
    """统一的异步JSON文件保存"""
    try:
        async with aiofiles.open(file_path, mode="w", encoding="utf-8") as f:
            await f.write(json.dumps(data, ensure_ascii=False, indent=4))

    except Exception as e:
        logger.error(f"Failed to save {file_path}: {e}")
        return False
    return True


async def bindname(qq: str, name: str, repo: MusicDataRepository) -> Tuple[bool, str]:
    md_name, md_uid, only_one = await name2uid(name)
    if not md_uid:
        return False, "找不到该玩家名称"

    if not only_one:
        return False, "找到多个玩家，请使用UID绑定"

    success = await save_player(qq, md_name, md_uid, repo)
    return success, md_name if success else "绑定失败"


async def binduid(qq: str, uid: str, repo: MusicDataRepository) -> Tuple[bool, str]:
    name = await uid2name(uid)
    logger.info(f"开始绑定{name}({uid})")
    if name == "User not Found":
        return False, "无效的玩家UID"

    success = await save_player(qq, name, uid, repo)
    return success, name if success else "绑定失败"


async def uid2name(uid: str) -> str:
    response = await url_to_msg(url=player_url + uid)
    if not response:
        logger.error("获取玩家信息失败")
        return "User not Found"
    tree = etree.HTML(response)
    if tree is None:
        return "User not Found"

    name_elements = tree.xpath(
        '//*[@id="app"]/section/div/div/div/section/div/div/div[1]/div/div[1]/h1',
    )
    if not name_elements or not name_elements[0].text:
        return "User not Found"

    name_element = name_elements[0].text
    # 页面标题格式类似 "玩家 XXX 的个人资料 - Muse Dash"，剔除固定前后缀
    name = name_element.strip()
    if "的个人资料" in name:
        name = name.split("的个人资料")[0].strip()
    return name or "User not Found"


async def name2uid(name: str) -> Tuple[str, str, bool]:
    response = await url_to_msg(url=search_url + quote(name, safe=""))
    if not response:
        return "", "", False
    try:
        players = json.loads(response)
    except json.JSONDecodeError:
        logger.warning(f"解析玩家搜索结果失败: {response[:200]}")
        return "", "", False
    return (
        (players[0][0], players[0][1], len(players) == 1) if players else ("", "", False)
    )


async def save_player(
    player_qq: str,
    player_name: str,
    player_uid: str,
    repo: MusicDataRepository,
) -> bool:
    player_data = await repo.get_players()
    player_data[player_qq] = [player_name, player_uid]
    return await repo.save_players(player_data)


async def unbind(qq: str, repo: MusicDataRepository) -> Tuple[bool, str]:
    """
    解除账号绑定
    返回: (是否成功, 玩家名称或错误信息)
    """
    player_data = await repo.get_players()

    if qq not in player_data:
        return False, "该账号未绑定"

    name = player_data[qq][0]
    del player_data[qq]

    success = await repo.save_players(player_data)
    return success, name if success else "解绑失败"


def find_existing_song(songs: dict, new_song: SongInfo) -> Optional[dict]:
    """检查是否已有相同歌曲的记录"""
    for song in songs.values():
        if song["uid"] == new_song["uid"] and song["dif"] == new_song["dif"]:
            return song
    return None


def update_song_info(existing_song: dict, new_song: SongInfo):
    """更新已有歌曲信息"""
    existing_song["acc"] = new_song["acc"]
    existing_song["ptt"] = new_song["ptt"]
