from nonebot import get_driver
from pydantic import BaseModel


class ConfigModel(BaseModel):
    md_download_portraits: bool = True
    is_b30: bool = True


config: ConfigModel = ConfigModel.model_validate(get_driver().config.model_dump())
