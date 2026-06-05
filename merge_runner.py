#!/usr/bin/env python3
"""网易云音乐歌单合并启动器
双击运行，自动合并预设方案的所有来源，导出 CSV 并创建临时歌单播放。

用法:
    python merge_runner.py           # 默认合并 "bf" 方案
    python merge_runner.py <方案名>  # 合并指定方案
"""

import sys, os, json, io, base64, subprocess, hashlib, requests
from datetime import datetime

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(PROJECT_DIR, "presets.json")
PLAYLISTS_DIR = os.path.join(PROJECT_DIR, "playlists")
PYTHON_EXE = os.path.join(PROJECT_DIR, r"cloud-music-mcp\.venv\Scripts\python.exe")
SRC_DIR = os.path.join(PROJECT_DIR, r"cloud-music-mcp\src")
COOKIES_FILE = os.path.join(SRC_DIR, r"cloud_music_mcp\storage\cookies.json")


def load_pyncm():
    sys.path.insert(0, SRC_DIR)
    import pyncm
    cookies = json.load(open(COOKIES_FILE, encoding="utf-8"))
    s = pyncm.Session()
    s.cookies.update(cookies)
    pyncm.SetCurrentSession(s)
    return pyncm


def fetch_daily_recommend(pyncm):
    from pyncm import apis

    @apis.WeapiCryptoRequest
    def GetDailyRecommendInternal():
        return "/weapi/v1/discovery/recommend/songs", {"limit": 30, "offset": 0, "total": True}

    result = GetDailyRecommendInternal()
    tracks = []
    if result["code"] == 200:
        for song in result["recommend"]:
            artist = song["artists"][0]["name"] if song.get("artists") else "?"
            album = song.get("album", {}).get("name", "")
            tracks.append({"id": song["id"], "name": song["name"], "artist": artist, "album": album})
    return tracks


def fetch_playlist(pyncm, pid):
    from pyncm import apis
    result = apis.playlist.GetPlaylistAllTracks(pid)
    tracks = []
    if result["code"] == 200:
        for song in result.get("songs", []):
            artist = song.get("ar", [{"name": "?"}])[0]["name"]
            album = song.get("al", {}).get("name", "")
            tracks.append({"id": song["id"], "name": song["name"], "artist": artist, "album": album})
    return tracks


def fetch_djradio(pyncm, rid):
    from pyncm import apis

    @apis.WeapiCryptoRequest
    def GetDjRadioPrograms(rid, offset=0, limit=200):
        return "/weapi/dj/program/byradio", {
            "radioId": str(rid), "offset": str(offset),
            "limit": str(limit), "asc": "false"
        }

    result = GetDjRadioPrograms(rid, limit=200)
    tracks = []
    if result["code"] == 200:
        for prog in result.get("programs", []):
            song = prog.get("mainSong", {})
            if song:
                artist = song.get("artists", [{"name": "?"}])[0]["name"]
                album = song.get("album", {}).get("name", "")
                tracks.append({"id": song["id"], "name": song["name"], "artist": artist, "album": album, "_dj": True})
    return tracks


def fetch_djprogram(pyncm, pid):
    from pyncm import apis

    @apis.WeapiCryptoRequest
    def GetDjProgramDetail(pid):
        return "/weapi/dj/program/detail", {"id": str(pid)}

    result = GetDjProgramDetail(pid)
    tracks = []
    if result["code"] == 200:
        prog = result.get("program", {})
        song = prog.get("mainSong", {})
        if song:
            artist = song.get("artists", [{"name": "?"}])[0]["name"]
            album = song.get("album", {}).get("name", "")
            tracks.append({"id": song["id"], "name": song["name"], "artist": artist, "album": album, "_dj": True})
    return tracks


def create_online_playlist(pyncm, name):
    from pyncm import apis
    result = apis.playlist.SetCreatePlaylist(name)
    if result.get("code") == 200:
        return result.get("id")
    return None


def add_tracks_to_online(pyncm, playlist_id, track_ids):
    from pyncm import apis
    result = apis.playlist.SetManipulatePlaylistTracks(
        trackIds=track_ids, playlistId=playlist_id, op="add"
    )
    return result.get("code") == 200


def play_in_app(playlist_id):
    import base64, json
    command = {"type": "playlist", "id": str(playlist_id), "cmd": "play"}
    json_str = json.dumps(command, separators=(",", ":"))
    encoded = base64.b64encode(json_str.encode("utf-8")).decode("utf-8")
    app_url = f"orpheus://{encoded}"
    try:
        os.startfile(app_url)
        return True
    except Exception:
        web_url = f"https://music.163.com/#/playlist?id={playlist_id}"
        os.startfile(web_url)
        return True


def is_track_valid(pyncm, song_id):
    """检查歌曲是否在主曲库中"""
    from pyncm import apis
    r = apis.track.GetTrackDetail([str(song_id)])
    if r["code"] == 200 and r.get("songs"):
        return r["songs"][0].get("name") is not None
    return False


def upload_to_cloud(pyncm, track):
    """上传歌曲到云盘，返回云端 song ID"""
    from pyncm import apis
    sid = str(track["id"])
    name = track["name"]
    artist = track["artist"]
    album = track.get("album", "") or ""

    print(f"    ☁️ 上传到云盘: {name} - {artist}...", end=" ", flush=True)

    # 1. 拿音频 URL
    ar = apis.track.GetTrackAudioV1([sid], level="standard")
    ad = ar["data"][0] if ar.get("data") else {}
    if ad.get("code") != 200:
        print("⚠️ 无音频")
        return None
    url = ad["url"]
    br = ad.get("br", 128000)

    # 2. 下载
    mp3 = requests.get(url, timeout=60).content

    # 3. 计算哈希
    md5 = hashlib.md5(mp3).hexdigest()
    size = len(mp3)
    fname = f"{name}.mp3"

    # 4. 拿上传令牌
    tr = apis.cloud.GetNosToken(filename=fname, md5=md5, fileSize=str(size), ext="mp3")
    result = tr.get("result", {})
    objectKey = result.get("objectKey", "")
    token = result.get("token", "")
    resourceId = result.get("resourceId", "")

    # 5. 上传文件
    apis.cloud.SetUploadObject(stream=mp3, md5=md5, fileSize=size, objectKey=objectKey, token=token)

    # 6. 校验
    cr = apis.cloud.GetCheckCloudUpload(md5=md5, ext="mp3", length=size, bitrate=br)
    cloud_sid = cr.get("songId", "0")

    # 7. 提交信息
    safe_name = name.replace(".", " ").replace("/", " ")
    safe_artist = artist.replace(".", " ")
    apis.cloud.SetUploadCloudInfo(
        resourceId=resourceId, songid=cloud_sid, md5=md5, filename=fname,
        song=safe_name, artist=safe_artist, album=album.replace(".", " "),
        bitrate=int(br / 1000)
    )

    # 8. 发布
    apis.cloud.SetPublishCloudResource(songid=cloud_sid)

    print(f"✓ (ID:{cloud_sid})")
    return cloud_sid


def main():
    preset_name = sys.argv[1] if len(sys.argv) > 1 else "bf"

    if not os.path.exists(PRESETS_FILE):
        print(f"❌ 预设文件不存在: {PRESETS_FILE}")
        input("按回车退出...")
        return

    presets = json.load(open(PRESETS_FILE, encoding="utf-8"))
    if preset_name not in presets:
        print(f"❌ 方案 '{preset_name}' 不存在")
        print(f"可用方案: {', '.join(presets.keys())}")
        input("按回车退出...")
        return

    info = presets[preset_name]
    sources = info.get("sources", [])
    if not sources:
        print(f"❌ 方案 '{preset_name}' 没有来源")
        input("按回车退出...")
        return

    print(f"🎵 开始合并方案: {preset_name}")
    print(f"   共 {len(sources)} 个来源\n")

    os.makedirs(PLAYLISTS_DIR, exist_ok=True)

    # 加载 pyncm
    pyncm = load_pyncm()

    # 按顺序拉取歌曲
    all_tracks = []
    seen_ids = set()
    source_stats = []

    SOURCE_LABELS = {"daily_recommend": "每日推荐", "playlist": "歌单", "djradio": "播客电台", "djprogram": "播客单集"}

    for i, src in enumerate(sources, 1):
        stype = src["type"]
        sid = src.get("id", "")
        label = SOURCE_LABELS.get(stype, stype)

        print(f"  [{i}/{len(sources)}] 获取 {label}", end="")
        if sid:
            print(f" (ID:{sid})...", end=" ")
        else:
            print("...", end=" ")

        if stype == "daily_recommend":
            tracks = fetch_daily_recommend(pyncm)
        elif stype == "playlist":
            tracks = fetch_playlist(pyncm, sid)
        elif stype == "djradio":
            tracks = fetch_djradio(pyncm, sid)
        elif stype == "djprogram":
            tracks = fetch_djprogram(pyncm, sid)
        else:
            print(f"⚠️ 未知类型，跳过")
            continue

        added = 0
        for t in tracks:
            if t["id"] not in seen_ids:
                seen_ids.add(t["id"])
                all_tracks.append(t)
                added += 1

        print(f"✓ {len(tracks)}首 → 新增{added}首")
        source_stats.append((label, len(tracks), added))

    print(f"\n📊 合并结果: {sum(s[1] for s in source_stats)}首 → 去重后 {len(all_tracks)}首")

    # DJ 来源的歌曲可能不在主曲库
    skipped = []
    for i, t in enumerate(all_tracks):
        if t.get("_dj") and not is_track_valid(pyncm, t["id"]):
            skipped.append(f'{t["name"]} - {t["artist"]}')
            all_tracks[i] = None
    all_tracks = [t for t in all_tracks if t is not None]
    if skipped:
        print(f"⚠️ 以下播客歌曲不在主曲库，已跳过: {', '.join(skipped)}\n")
    else:
        print()

    # 导出 CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    csv_path = os.path.join(PLAYLISTS_DIR, f"{preset_name}_{timestamp}.csv")
    with open(csv_path, "w", encoding="utf-8-sig") as f:
        f.write("ID,Name,Artist,Album\n")
        for t in all_tracks:
            name = (t["name"] or "").replace('"', '""')
            artist = (t["artist"] or "").replace('"', '""')
            album = (t["album"] or "").replace('"', '""')
            f.write(f'{t["id"]},"{name}","{artist}","{album}"\n')
    print(f"📄 已导出: {csv_path}")

    # 创建临时在线歌单
    playlist_name = f"[合并] {preset_name} {timestamp}"
    print(f"\n🔧 创建临时歌单: {playlist_name}...", end=" ")
    pid = create_online_playlist(pyncm, playlist_name)
    if pid:
        print(f"✓ (ID:{pid})")

        # 分批添加歌曲（倒序添加，确保每日推荐在歌单最前面）
        batch_size = 200
        track_ids = [str(t["id"]) for t in reversed(all_tracks)]
        total_added = 0
        for j in range(0, len(track_ids), batch_size):
            batch = track_ids[j:j + batch_size]
            if add_tracks_to_online(pyncm, pid, batch):
                total_added += len(batch)
            print(f"  添加歌曲 {total_added}/{len(track_ids)}", end="\r")
        print(f"\n  共添加 {total_added} 首")

        # 用 cloudmusic-auto-player 在桌面应用中播放歌单
        import subprocess
        print("▶️  正在桌面应用播放...")
        play_in_app(pid)

        # 播放启动后删除临时歌单
        import time
        time.sleep(3)
        from pyncm import apis
        apis.playlist.SetRemovePlaylist([pid])
        print("🧹 临时歌单已清理")
    else:
        print("⚠️ 创建失败，请检查登录状态")

    print(f"\n✅ 完成!")
    try:
        input("按回车退出...")
    except (EOFError, OSError):
        pass


if __name__ == "__main__":
    main()
