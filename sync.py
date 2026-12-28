"""Maintain an account-bound, private, free-to-play copy of NetEase likes."""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime

from cloud import BINDING, Cloud, HOME, SyncError, save

TITLE = "我喜欢的音乐（免费版）"
FREE = (0, 8)


def playlists(client, uid):
    offset = 0
    owned = {}
    while True:
        page = client.call("user/playlist", uid=uid, offset=offset, limit=200, includeVideo="true")
        rows = page["playlist"]
        for item in rows:
            if item["userId"] == uid:
                owned[item["id"]] = item
        if not page.get("more"):
            break
        if not rows:
            raise SyncError("歌单分页不完整。")
        offset += len(rows)
    sources = [p for p in owned.values() if p["specialType"] == 5]
    if len(sources) != 1:
        raise SyncError("无法唯一识别当前账号的红心歌单。")
    source = sources[0]["id"]
    if BINDING.exists():
        info = json.loads(BINDING.read_text(encoding="utf-8"))
        if info["uid"] != uid or info["source"] != source or info["target"] not in owned:
            raise SyncError("本机绑定与当前账号或歌单不一致，已停止。")
        return source, info["target"]
    if any(p["name"] == TITLE for p in owned.values()):
        raise SyncError("已有同名歌单，未自动接管。请先改名再试。")
    return source, None


def read_tracks(client, uid, pid, *, source):
    item = client.call("v6/playlist/detail", id=pid, n=1, s=0)["playlist"]
    ids = checked_tracks(item, uid, pid, source=source)
    if source and set(client.call("song/like/get", uid=uid)["ids"]) != set(ids):
        raise SyncError("红心列表与歌单明细不一致，稍后重试。")
    return ids


def checked_tracks(item, uid, pid, *, source):
    if item["id"] != pid or item["userId"] != uid:
        raise SyncError("歌单所有者或 ID 不符。")
    if source:
        if item["specialType"] != 5:
            raise SyncError("来源不是当前用户的红心歌单。")
    elif item["specialType"] != 0 or item["name"] != TITLE or item["privacy"] != 10:
        raise SyncError("目标必须是本工具创建的同名私密普通歌单。")
    rows = item["trackIds"] or []
    ids = [row["id"] for row in rows]
    # NetEase may exclude both kinds of cloud entries (t = 1 or 2) from the count.
    public_count = sum(row.get("t") not in (1, 2) for row in rows)
    if item["trackCount"] not in (len(ids), public_count) or len(set(ids)) != len(ids):
        kind = "红心" if source else "免费版"
        raise SyncError(f"{kind}歌单计数不一致（显示 {item['trackCount']}、"
                        f"普通 {public_count}、共 {len(ids)}、去重 {len(set(ids))}），稍后重试。")
    return ids


def classify(fee, rights):
    if fee not in FREE or rights["fee"] not in FREE:
        return "付费或会员"
    if rights["st"] != 0 or rights["pl"] <= 0:
        return "不可播"
    # Some free tracks have fl=0 but explicitly list a free standard quality.
    if rights["fl"] > 0 or any(
        item["chargeType"] == 0 and 0 < item["rate"] <= rights["pl"]
        for item in rights.get("chargeInfoList") or []
    ):
        return "免费"
    return "未确认免费"


def select_tracks(client, ids):
    reasons = Counter()
    wanted = []
    for start in range(0, len(ids), 400):
        batch = ids[start:start + 400]
        data = client.call("v3/song/detail", c=json.dumps([{"id": i} for i in batch]))
        fees = {song["id"]: song["fee"] for song in data["songs"]}
        privileges = {p["id"]: p for p in data["privileges"]}
        if set(batch) != fees.keys() or set(batch) != privileges.keys():
            raise SyncError("歌曲权限信息不完整，保留原歌单，稍后重试。")
        for track in batch:
            reason = classify(fees[track], privileges[track])
            reasons[reason] += 1
            if reason == "免费":
                wanted.append(track)
    if not wanted:
        raise SyncError("没有确认可免费播放的曲目，未清空或创建歌单。")
    return wanted, reasons


def create_private(client, uid, source):
    result = client.call("playlist/create", name=TITLE, privacy=10, type="NORMAL")
    item = result["playlist"]
    if item["userId"] != uid or item["id"] == source or item["privacy"] != 10:
        raise SyncError("创建结果未确认私密歌单，已停止。")
    target = item["id"]
    save(BINDING, json.dumps(dict(uid=uid, source=source, target=target)).encode())
    return target


def change_tracks(client, target, op, ids):
    # NetEase prepends each individual addition, including within a batch.
    pending = ids[::-1] if op == "add" else ids
    for start in range(0, len(pending), 100):
        batch = pending[start:start + 100]
        client.call("playlist/manipulate/tracks", pid=target, op=op,
                    trackIds=json.dumps(batch), imme="true")


def difference(wanted, current):
    desired, existing = set(wanted), set(current)
    return [i for i in wanted if i not in existing], [i for i in current if i not in desired]


def sync(apply):
    client = Cloud()
    uid = client.restore()
    source, target = playlists(client, uid)
    if target == source:
        raise SyncError("禁止修改红心歌单。")
    ids = read_tracks(client, uid, source, source=True)
    wanted, counts = select_tracks(client, ids)
    if apply and not target:
        target = create_private(client, uid, source)
    current = read_tracks(client, uid, target, source=False) if target else []
    add, remove = difference(wanted, current)
    details = "，".join(f"{key} {count}" for key, count in counts.items())
    summary = (f"红心 {len(ids)} 首，保留 {len(wanted)} 首（{details}），"
               f"新增 {len(add)} 首，移出 {len(remove)} 首")
    if not apply:
        order = "，将对齐红心顺序" if current != wanted and not add and not remove else ""
        return "预览 · " + summary + order
    change_tracks(client, target, "add", add)
    change_tracks(client, target, "del", remove)
    if add or remove:
        current = read_tracks(client, uid, target, source=False)
    if set(current) != set(wanted):
        missing, extra = difference(wanted, current)
        raise SyncError(f"写入后回读还差 {len(missing)} 首，多 {len(extra)} 首，下次同步会重试。")
    if current != wanted:
        client.call("playlist/manipulate/tracks", pid=target, op="update",
                    trackIds=json.dumps(wanted))
        if read_tracks(client, uid, target, source=False) != wanted:
            raise SyncError("歌曲已同步，顺序仍与原歌单不同。")
    return f"同步成功 · {summary}\nhttps://music.163.com/#/playlist?id={target}"


def main():
    parser = argparse.ArgumentParser(description="同步网易云「我喜欢的音乐（免费版）」")
    parser.add_argument("--sync", action="store_true", help="实际写入，默认只读预览")
    args = parser.parse_args()
    code = 0
    try:
        message = sync(args.sync)
    except SyncError as error:
        message, code = str(error), 1
    except Exception as error:
        message, code = f"同步中断（{type(error).__name__}），请检查网易云接口或本地环境。", 1
    report = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}"
    if args.sync:
        save(HOME / "status.txt", report.encode("utf-8-sig"))
    if sys.stdout:
        print(report)
    return code


if __name__ == "__main__":
    sys.exit(main())
