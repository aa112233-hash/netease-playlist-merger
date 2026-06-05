---
name: merge-playlist
description: 网易云音乐歌单预设管理 & 合并。支持多套命名方案、多来源类型（每日推荐/歌单/播客），按顺序合并去重并导出。
allowed-tools: Bash(python presets.py:*) Bash(cd *) Write(E:\\claude code\\gcwenjian\\playlists\\*)
---

# 网易云音乐歌单合并

## 触发场景

当用户说"合并 X"、"合并歌单"、"查看方案"、"新建方案"、"删除方案"、"预设" 等指令时执行。

## 核心概念

- **方案（Preset）**：给一组来源起名存起来，按顺序合并
- **来源类型**：
  - `daily_recommend` — 每日推荐（API 接口，无需 ID）
  - `playlist` — 歌单（需 ID）
  - `djradio` — 播客（需 ID）
- **去重规则**：按歌曲 ID 去重，保留首次出现（**顺序靠前的来源优先**）

## 存储文件

- 预设：`E:\claude code\gcwenjian\presets.json`
- 脚本：`E:\claude code\gcwenjian\presets.py`
- 输出：`E:\claude code\gcwenjian\playlists\`

## 预设管理命令

```bash
python presets.py list                                    # 列出所有方案
python presets.py show <name>                             # 方案详情
python presets.py create <name>                           # 创建空方案
python presets.py delete <name>                           # 删除方案
python presets.py add-source <name> <type> [id]           # 追加来源
python presets.py remove-source <name> <index>            # 按序号移除来源
python presets.py reorder <name> <i1> <i2> ...            # 重排顺序
```

## 合并执行流程

用户说"合并 bf"时的步骤：

### 1. 读取预设
读取 `presets.json`，获取 `sources` 列表。如用户临时加减（"合并 bf + 歌单xxx"），在列表基础上增减。

### 2. 按来源类型获取歌曲

对 sources 中每一项，**严格按顺序**拉取歌曲：

**daily_recommend（每日推荐）**：
用 pyncm 脚本调 API：
```bash
"E:\claude code\gcwenjian\cloud-music-mcp\.venv\Scripts\python.exe" -X utf8 -u -c "
import sys, json, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, r'E:\claude code\gcwenjian\cloud-music-mcp\src')
import pyncm
cookies = json.load(open(r'E:\claude code\gcwenjian\cloud-music-mcp\src\cloud_music_mcp\storage\cookies.json', encoding='utf-8'))
s = pyncm.Session(); s.cookies.update(cookies); pyncm.SetCurrentSession(s)
from pyncm import apis

@apis.WeapiCryptoRequest
def GetDailyRecommendInternal():
    return '/weapi/v1/discovery/recommend/songs', {'limit': 30, 'offset': 0, 'total': True}
result = GetDailyRecommendInternal()
if result['code'] == 200:
    for song in result['recommend']:
        artist = song['artists'][0]['name'] if song.get('artists') else '?'
        album = song['album']['name'] if song.get('album') else ''
        print(f'{song[\"id\"]}|{song[\"name\"]}|{artist}|{album}')
"
```

**playlist（歌单）**：
调用 `ben-music-mcp` 的 `get_playlist(id)` 工具。

**djradio（播客）**：
用 pyncm 脚本：
```bash
"E:\claude code\gcwenjian\cloud-music-mcp\.venv\Scripts\python.exe" -X utf8 -u -c "
import sys, json, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.path.insert(0, r'E:\claude code\gcwenjian\cloud-music-mcp\src')
import pyncm
cookies = json.load(open(r'E:\claude code\gcwenjian\cloud-music-mcp\src\cloud_music_mcp\storage\cookies.json', encoding='utf-8'))
s = pyncm.Session(); s.cookies.update(cookies); pyncm.SetCurrentSession(s)
from pyncm import apis

@apis.WeapiCryptoRequest
def GetDjRadioPrograms(rid, offset=0, limit=200, asc=False):
    return '/weapi/dj/program/byradio', {
        'radioId': str(rid), 'offset': str(offset),
        'limit': str(limit), 'asc': 'true' if asc else 'false'
    }
r = GetDjRadioPrograms('{RADIO_ID}', limit=200)
if r['code'] == 200:
    for prog in r.get('programs', []):
        song = prog.get('mainSong', {})
        if song:
            artist = song.get('artists', [{'name':'?'}])[0]['name']
            album = song.get('album', {}).get('name', '')
            print(f'{song[\"id\"]}|{song[\"name\"]}|{artist}|{album}')
"
```

### 3. 去重合并
- 按歌曲 `id` 去重，保留第一次出现
- 统计来源数、原始总数、去重后数量

### 4. 导出文件
写入 CSV 到 `playlists/` 目录：
- 文件名：`{方案名}_{YYYYMMDD_HHMM}.csv`
- 格式：`ID,Name,Artist,Album`

### 5. 结果汇报
向用户报告：方案名、各来源歌曲数、去重后总数、导出路径。

## 获取歌单 ID 的方法

- 用户自己的歌单：运行 pyncm 脚本获取 `GetUserPlaylists`
- 排行榜：ben-music-mcp 的 `get_toplist(name)`
- 搜索：ben-music-mcp 的 `get_song_info(keywords)`

## 注意事项

- 合并时 songs 顺序严格按 sources 顺序排列
- CSV 用 UTF-8 BOM 编码（Excel 兼容）
- 每次合并后汇报摘要信息
