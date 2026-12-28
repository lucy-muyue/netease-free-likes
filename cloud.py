"""NetEase playlist metadata and Windows-local sign-in."""
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path

import requests

HOME = Path(os.environ["LOCALAPPDATA"]) / "NeteaseFreeLikes"
SESSION = HOME / "session.dpapi"
BINDING = HOME / "playlist.json"
SITE = "https://music.163.com"


class SyncError(Exception):
    pass


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def protect(data, *, decrypt=False):
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.addressof(buffer))
    output = Blob()
    api = ctypes.windll.crypt32
    operation = api.CryptUnprotectData if decrypt else api.CryptProtectData
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise SyncError("Windows 无法处理本地登录信息，请用原 Windows 用户重新登录。")
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(path)


class Cloud:
    def __init__(self):
        self.http = requests.Session()
        self.http.headers.update({"Referer": SITE + "/", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})

    def call(self, endpoint, **form):
        csrf = self.http.cookies.get_dict().get("__csrf")
        query = {"csrf_token": csrf} if csrf else {}
        try:
            res = self.http.post(SITE + "/api/" + endpoint, params=query, data=form,
                                 timeout=(8, 25), allow_redirects=False)
            res.raise_for_status()
            data = res.json()
        except requests.RequestException as exc:
            raise SyncError(f"{endpoint} 请求失败（{type(exc).__name__}），请检查网络。") from None
        if data.get("code") in (301, 302):
            raise SyncError("网易云登录已过期，请重新运行登录。")
        if data.get("code") != 200:
            raise SyncError(f"网易云 {endpoint} 返回错误码 {data.get('code')}。")
        return data

    def account(self):
        profile = self.call("nuser/account/get").get("profile")
        if not profile:
            raise SyncError("网易云未确认登录，请双击「重新登录.cmd」。")
        return int(profile["userId"])

    def remember(self, expected):
        uid = self.account()
        if BINDING.exists():
            expected = json.loads(BINDING.read_text(encoding="utf-8"))["uid"]
        if expected and uid != expected:
            raise SyncError("登录账号与目标账号不一致，未保存。")
        cookies = {k: v for k, v in self.http.cookies.get_dict().items()
                   if k in ("MUSIC_U", "__csrf", "NMTID")}
        if not cookies.get("MUSIC_U"):
            raise SyncError("未取得有效的登录会话。")
        save(SESSION, protect(json.dumps({"uid": uid, "cookies": cookies}).encode()))

    def restore(self):
        if not SESSION.exists():
            raise SyncError("请先双击「重新登录.cmd」并登录网易云音乐。")
        auth = json.loads(protect(SESSION.read_bytes(), decrypt=True))
        for key, value in auth["cookies"].items():
            self.http.cookies.set(key, value, domain=".music.163.com", secure=True)
        if self.account() != auth["uid"]:
            raise SyncError("登录账号变化，请重新登录。")
        return auth["uid"]
