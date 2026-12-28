# 我喜欢的音乐（免费版）

简体中文 · [English](README.en.md)

在 Windows 上把网易云的红心列表同步到同一账号下的专用私密歌单。只读取红心列表，按原顺序保留可免费完整播放的歌曲。程序只处理歌曲编号和权限信息，不下载音频。

## 日常使用

- 像平时一样在原歌单点红心或取消红心，循环播放时选择「我喜欢的音乐（免费版）」。
- 在这台电脑登录 Windows 并联网时，每 30 分钟自动检查一次。网易云客户端可以关闭。手机上做的改动也会在下次同步时读到。
- 需要马上更新时双击 `立即同步.cmd`。授权过期时双击 `重新登录.cmd`，在独立窗口登录原账号。登录成功后会同步一次。
- 查看最近一次运行结果时，在资源管理器地址栏输入 `%LOCALAPPDATA%\NeteaseFreeLikes\status.txt`。
- 请保留项目目录。计划任务使用绝对路径。如要移动目录，先移除任务，移动后再安装。

**请在原歌单维护收藏。** 免费版的歌曲和顺序会跟随红心列表，手工加进免费版的歌曲可能在下次同步时移出。重命名或公开免费版会让同步停止。已有的同名歌单不会被自动接管。

## 首次安装

适用于 64 位 Windows、Python 3.10 以上、Windows PowerShell 5.1 和 Microsoft Edge WebView2 Runtime。在项目目录打开 PowerShell。

```powershell
python -m pip install -r requirements.txt
python login.py
python sync.py
python sync.py --sync
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\schedule.ps1 install
```

登录窗口直接打开网易云官网。首次运行从微软 NuGet 下载固定版本的 WebView2 SDK，校验 SHA-256 后只使用所需的三个 DLL。登录信息用 Windows DPAPI 在当前用户下加密保存在 `%LOCALAPPDATA%\NeteaseFreeLikes`。该目录还存放歌单绑定、运行结果和登录组件。请勿上传或共享这个目录。

`python sync.py` 仅预览。加上 `--sync` 才会创建、增删或排序。程序只管理自己创建并绑定的私密普通歌单，核对账户、歌单 ID、名称、类型和隐私状态。运行期间无需 GitHub 凭据或 GitHub Actions。

## 任务管理

```powershell
# 查看上次结果和下次触发时间
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\schedule.ps1 status

# 只停止自动同步，保留网易云的歌单
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\schedule.ps1 remove

# 运行离线测试
python -m unittest -v
```

## 筛选与核对

1. 登录后用红心歌单的全部曲目编号与喜欢列表交叉核对。分批读取详情，避免只拿到前 1,000 首。部分云盘曲目不计入页面显示的总数。
2. 歌曲与权限两处的费用标记须为 0 或 8，状态正常且有可播放音质。还须有免费码率，或有明确标注为免费的可播放音质。仅高音质、下载需要会员的歌曲可以保留。
3. 每次重新检查权限，加入新增的免费歌曲，移出取消红心、转为收费或不可播的歌曲。写入后回读并核对编号和顺序。曲目数据不完整或筛选结果为空时停止写入，避免意外清空。
4. 同步依赖网易云网页接口。平台可能变更接口、版权或登录有效期。曲目能否完整播放按同步时平台返回的权限判断，已加载的播放队列可能需要重新从免费版歌单开始播放。
