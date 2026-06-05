# 网易云音乐 歌单合并工具

多来源歌单预设管理 & 合并，支持每日推荐、私人雷达、会员雷达、播客电台。一键导出 CSV 并在桌面应用播放。

## 快速开始

```bash
# 1. 安装依赖
uv pip install -r requirements.txt

# 2. 扫码登录
python -c "import sys; sys.path.insert(0,'cloud-music-mcp/src/cloud_music_mcp'); from auth import login_via_qrcode; print(login_via_qrcode())"

# 3. 合并方案
python merge_runner.py bf
```

双击 `合并歌单.bat` 即可一键合并并播放。

## 预设管理

```bash
python presets.py list                    # 查看所有方案
python presets.py show bf                 # 方案详情
python presets.py create <name>           # 创建空方案
python presets.py add-source <name> <type> [id]  # 追加来源
python presets.py delete <name>           # 删除方案
```

## 来源类型

| 类型 | 说明 | 示例 |
|------|------|------|
| `daily_recommend` | 每日推荐 | 无需 ID |
| `playlist` | 歌单 | `playlist 3136952023` |
| `djradio` | 播客电台 | `djradio 1231388827` |
| `djprogram` | 播客单集 | `djprogram 3086212143` |

## 方案结构 (presets.json)

```json
{
  "bf": {
    "sources": [
      {"type": "daily_recommend"},
      {"type": "playlist", "id": "3136952023"},
      {"type": "playlist", "id": "8402996200"},
      {"type": "djradio", "id": "1231388827"}
    ],
    "created_at": "2026-06-05"
  }
}
```

## 依赖

- Python >= 3.10
- pyncm
- qrcode, Pillow
- requests
