"""Isolated, one-request CLI for the optional Yunzai entry."""

import asyncio
import base64
import json
import sys
from pathlib import Path

import nonebot


async def main():
    uid, command = sys.argv[1:]
    if not uid.isdecimal() or len(command) > 200:
        raise ValueError("Invalid arguments")
    Path("data/md_data").mkdir(exist_ok=True, parents=True)
    nonebot.init(_env_file=None, log_level="ERROR")
    if not nonebot.load_plugin("nonebot_plugin_md"):
        raise RuntimeError("MD plugin unavailable")
    from nonebot_plugin_md.b30 import mdbot

    result = await mdbot(uid, command)
    payload = (
        {"image": base64.b64encode(result).decode()}
        if isinstance(result, bytes)
        else {"text": result}
    )
    print(json.dumps(payload))


if __name__ == "__main__":
    asyncio.run(main())
