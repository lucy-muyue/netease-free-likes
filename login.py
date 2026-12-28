"""Sign in through the NetEase site in a dedicated, private WebView2 window."""
import argparse
import base64
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import requests

from cloud import Cloud, HOME, SyncError, protect

VERSION = "1.0.4402.50"
SHA256 = "ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b"
SDK = HOME / VERSION
FILES = ("lib/net462/Microsoft.Web.WebView2.Core.dll",
         "lib/net462/Microsoft.Web.WebView2.WinForms.dll",
         "runtimes/win-x64/native/WebView2Loader.dll")


def install_sdk():
    if all((SDK / Path(name).name).exists() for name in FILES):
        return
    url = ("https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/"
           f"{VERSION}/microsoft.web.webview2.{VERSION}.nupkg")
    res = requests.get(url, timeout=60)
    res.raise_for_status()
    if hashlib.sha256(res.content).hexdigest() != SHA256:
        raise SyncError("WebView2 安装包校验失败。")
    SDK.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(res.content)) as archive:
        for name in FILES:
            (SDK / Path(name).name).write_bytes(archive.read(name))


def main():
    parser = argparse.ArgumentParser(description="在独立窗口登录网易云音乐官网")
    parser.add_argument("--expected-user", type=int)
    args = parser.parse_args()
    install_sdk()
    script = Path(__file__).with_name("login-window.ps1")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-STA",
                             "-ExecutionPolicy", "RemoteSigned", "-File", str(script),
                             str(SDK)], stdout=subprocess.PIPE)
    if result.returncode or not result.stdout.strip():
        raise SyncError("没有收到网易云登录确认。")
    cookies = json.loads(protect(base64.b64decode(result.stdout), decrypt=True))
    client = Cloud()
    for name, value in cookies.items():
        client.http.cookies.set(name, value, domain=".music.163.com", secure=True)
    client.remember(args.expected_user)
    print("网易云登录成功，已在本机加密保存。")


if __name__ == "__main__":
    try:
        main()
    except SyncError as error:
        sys.exit(str(error))
