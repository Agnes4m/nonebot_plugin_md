<!-- markdownlint-disable MD026 MD031 MD033 MD036 MD041 MD046 MD047 MD051 -->
<div align="center">
  <img src="./img/logo.png" width="180" height="180"  alt="AgnesDigitalLogo">
  <br>
  <p><img src="https://s2.loli.net/2022/06/16/xsVUGRrkbn1ljTD.png" width="240" alt="NoneBotPluginText"></p>
</div>

<div align="center">

# nonebot_plugin_md

_✨游戏慕斯快跑(muse dash)查询✨_


<img src="https://img.shields.io/badge/python-3.9+-blue?logo=python&logoColor=edb641" alt="python">
<a href ="LICENSE"> 
<img src="https://img.shields.io/github/license/Agnes4m/nonebot_plugin_md">
</a>
<img src="https://img.shields.io/badge/nonebot-2.1.0+-red.svg" alt="NoneBot">
<a href="https://pypi.python.org/pypi/nonebot_plugin_md">
<img src="https://img.shields.io/pypi/v/nonebot_plugin_md?logo=python&logoColor=edb641" alt="python">
</a>
</br>
  <a href="https://github.com/astral-sh/ruff">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/charliermarsh/ruff/main/assets/badge/v2.json" alt="ruff">
  </a>
  <a href="https://github.com/psf/black">
    <img src="https://img.shields.io/badge/code%20style-black-000000.svg?logo=python&logoColor=edb641" alt="black">
  </a>

<img src="https://img.shields.io/badge/alconna-0.58.3+-red.svg" alt="NoneBot">    

</br>
<a href="http://qm.qq.com/cgi-bin/qm/qr?_wv=1027&k=0u2VnosCsDG05IPlQ4SvhCTVLpWqyEqZ&authKey=zEfR1qR358aH4bksKXMwns3nNd1r395ignXLDExp2xG8ENaIzgrAd6%2FRRAo%2B8QR2&noverify=0&group_code=424506063">
        <img src="https://img.shields.io/badge/QQ%E7%BE%A4-424506063-orange?style=flat-square" alt="QQ Chat Group">
</a>

</div>

## 说明

使用从MuseDash.moe摸来的数据及api开发的喵斯查分bot，可以实现绑定qq和md账号、查询b30、查询曲目信息、查询难度排行等功能

### 截图展示

![B30 成绩单示例（模拟成绩）](./img/b30.png)

示例使用模拟成绩。每张卡片展示封面、准确率、单曲 PTT、等级、谱面定数、得分和本次使用的角色与精灵。同一谱面保留准确率最高的记录，准确率相同则取高分。按单曲 PTT 降序展示前 30 张谱面。

### 立绘与缓存

首次查询按需从 [MuseDash.moe](https://musedash.moe/) 和 [Muse Dash BWIKI](https://wiki.biligame.com/md/) 获取封面及立绘缩略图。已映射 26 个角色形态和 12 个精灵。未匹配或下载失败时仍显示名称。角色、精灵及封面版权归相应权利人所有。

缓存位于 `data/md_data/covers/` 和 `data/md_data/portraits/`。删除对应图片可在下次查询时刷新。关闭自动获取立绘后仍使用已缓存的图片，不影响封面与成绩查询。

## 主要功能

- 初始化：发送 `md update`
- 绑定账号：发送 `md binduid <uid>` 或 `md bindname <名字>`
- 查询 b30 成绩单：发送 `md b30`
- 曲目查询：`md song <曲目名>`、难度排行：`md dif <等级>`

## 绑定账号（第一次使用请先看这里）

`/md b30` 是根据**当前 QQ（机器人收到的 user_id）**去找你绑定的 Muse Dash 账号的。没有绑定时，查询会返回“找不到捏，可能是没绑，试试/md help”。所以第一次使用请按下面顺序操作：

### 1. 先更新曲库

```
/md update
```

b30 成绩单要靠曲库和难度表计算 PTT，首次使用（或曲库过旧）先执行这条。

### 2. 拿到你的 UID（推荐）

打开 [MuseDash.moe](https://musedash.moe/) 搜索你的玩家名并进入个人主页，地址栏形如 `https://musedash.moe/player/123456`，其中 `123456` 就是 UID。

### 3. 绑定

两种方式任选其一：

```
/md binduid <uid>       # 推荐：按 UID 精确绑定，不会重名
/md bindname <名字>     # 按名字搜索绑定；搜到多个同名玩家会失败，需改用 binduid
```

绑定成功会回复 `就你小子叫<名字>(<QQ>)啊！`。绑定关系保存在服务端的 `data/md_data/players.json`，按 QQ 区分，每个 QQ 只能绑一个账号。

### 4. 验证

```
/md b30
```

能生成成绩单图片就说明绑定成功了。

### 换绑 / 解绑

```
/md unbind             # 解除当前 QQ 的绑定
/md binduid <新uid>    # 再绑新账号
```

> 如果只是想临时查别人的成绩、不想绑定，可以用 `/md b30name <名字>`（搜到多个同名结果时只取第一个）。

## 使用

```base
/md help呼出此菜单
/md b30:查询当前qq绑定账号b30
/md update:更新曲库及难度表，首次使用需要更新
/md binduid uid:使用指定uid与当前qq进行绑定
/md bindname 名字:使用指定名字账号与当前qq进行绑定，搜索结果不唯一时无法绑定
/md unbind:解除当前qq账号绑定
/md b30name 名字:查询指定名字账号b30，搜索结果不唯一时返回第一个结果
/md dif 等级:查询指定等级难度排行
/md song 曲目名称:查询指定歌曲信息，支持模糊匹配
```

## 配置(env)

```env
# 启用b30快捷指令
is_b30=true
# 是否从 BWIKI 获取缺失的角色和精灵图片
md_download_portraits=true
```


## 安装

以下提到的方法 任选**其一** 即可

<details open>
<summary>[推荐] 使用 nb-cli 安装</summary>
在 nonebot2 项目的根目录下打开命令行, 输入以下指令即可安装

```bash
nb plugin install nonebot_plugin_md
```

</details>

<details>
<summary>使用包管理器安装</summary>
在 nonebot2 项目的插件目录下, 打开命令行, 根据你使用的包管理器, 输入相应的安装命令

<details>
<summary>pip</summary>

```bash
pip install nonebot-plugin-md
```

</details>
<details>
<summary>pdm</summary>

```bash
pdm add nonebot-plugin-md
```

</details>
<details>
<summary>poetry</summary>

```bash
poetry add nonebot-plugin-md
```

</details>
<details>
<summary>conda</summary>

```bash
conda install nonebot-plugin-md
```

</details>
</details>

## 其他

- 本项目原因是几乎找不到开源的md查询插件，因此自己做个开源的，欢迎大佬提iss和pr
- 如果本插件对你有帮助，不要忘了点个Star~
- 本项目仅供学习使用，请勿用于商业用途
- [更新日志](./docs/update.md)
- [AGPL-3.0 License](https://github.com/Agnes4m/nonebot_plugin_md/blob/main/LICENSE) ©[@Agnes4m](https://github.com/Agnes4m)

## 🌐 感谢

- [MDbot](https://github.com/Doctorade/MDBot)- 源代码来源

绑定后用 `md 档案` 查看 B30 摘要，`md 对比` 和上次不同的成绩对比，`md 单曲 歌名` 查询个人各难度记录（含 B30 之外）。普通绑定查询保留最近两份不同的 B30 快照，按游戏 UID 存在 data/md_data/scores.sqlite3。按昵称查他人不会写入快照。

### 可选 Miao-Yunzai 入口（实验性）

在独立的 Python 虚拟环境中从此仓库安装 MD 插件。把 yunzai/md.js 和 yunzai/bridge.py 放入云崽 plugins/example 下，将 MD_PYTHON 环境变量设为该环境的 Python 绝对路径，重启云崽。使用 #md help、#md 绑定uid、#md 档案、#md b30 等指令。首次由主人执行 #md update。默认数据目录 data/md-bridge，可通过 MD_ROOT 调整。每次查询启动独立 Python 进程，单实例串行处理，超时 120 秒。需要云崽提供全局 segment.image。不要与另一个机器人进程共用绑定目录。
