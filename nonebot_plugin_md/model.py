from typing import TypedDict


class SongInfo(TypedDict):
    """同一次游玩的谱面成绩与搭配。"""

    chart: int
    uid: str
    dif: str
    acc: float
    ptt: float
    diffdiff: float
    name: str
    pic: str
    score: str
    role: str
    pat: str
