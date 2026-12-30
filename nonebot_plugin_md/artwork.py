"""按需缓存 B30 图片。网络或磁盘失败时仍可生成纯文字成绩。"""

import asyncio
import base64
import json
import tempfile
from pathlib import Path

import aiohttp
from nonebot.log import logger

PORTRAITS = json.loads(
    Path(__file__).with_name("template").joinpath("portraits.json").read_text("utf-8"),
)
LIMIT = 1024 * 1024


def valid(data: bytes, kind: str) -> bool:
    if kind == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(
            b"IEND\xaeB`\x82",
        )
    return (
        data[:4] == b"RIFF"
        and data[8:12] == b"WEBP"
        and len(data) == int.from_bytes(data[4:8], "little") + 8
    )


def save(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


async def load(session, gate, url: str, path: Path, kind: str, download: bool) -> str:
    async with gate:
        try:
            data = await asyncio.to_thread(path.read_bytes)
        except OSError:
            data = b""
        if not valid(data, kind):
            if not download:
                return ""
            try:
                headers = (
                    {"Referer": "https://wiki.biligame.com/md/"}
                    if kind == "png"
                    else {}
                )
                async with session.get(
                    url, headers=headers, allow_redirects=False,
                ) as resp:
                    resp.raise_for_status()
                    buf = bytearray()
                    async for chunk in resp.content.iter_chunked(65536):
                        if len(buf) + len(chunk) > LIMIT:
                            return ""
                        buf.extend(chunk)
                    data = bytes(buf)
                if not valid(data, kind):
                    return ""
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                logger.debug(f"图片暂不可用 {path.name}: {exc}")
                return ""
            try:
                await asyncio.to_thread(save, path, data)
            except OSError as exc:
                logger.warning(f"无法缓存图片 {path.name}: {exc}")
        return f"data:image/{kind};base64," + base64.b64encode(data).decode()


async def prepare_artwork(songs, root: Path, download_portraits: bool) -> dict:
    from hashlib import sha256

    gate = asyncio.Semaphore(8)
    covers = {}
    portraits = {}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
        for song in songs.values():
            url = song["pic"]
            if url and url not in covers:
                path = root / "covers" / (sha256(url.encode()).hexdigest() + ".webp")
                covers[url] = asyncio.create_task(
                    load(session, gate, url, path, "webp", True),
                )
            for name in (song["role"], song["pat"]):
                if name in PORTRAITS and name not in portraits:
                    path = root / "portraits" / (name + ".png")
                    portraits[name] = asyncio.create_task(
                        load(
                            session,
                            gate,
                            PORTRAITS[name],
                            path,
                            "png",
                            download_portraits,
                        ),
                    )
        tasks = [*covers.values(), *portraits.values()]
        if tasks:
            try:
                await asyncio.wait_for(asyncio.gather(*tasks), timeout=12)
            except asyncio.TimeoutError:
                logger.debug("部分 B30 图片超时，使用已有素材")
    for song in songs.values():
        task = covers.get(song["pic"])
        song["pic"] = task.result() if task and not task.cancelled() else ""
    return {k: t.result() for k, t in portraits.items() if not t.cancelled() and t.result()}
