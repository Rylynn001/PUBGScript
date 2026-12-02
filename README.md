# PUBG 音效提醒

## 在 Windows 上启动

激活自己的 Conda 环境后，在项目目录安装依赖并启动。使用 PyCharm 时，也可以选择项目解释器并运行 `app` 配置。

```powershell
python -m pip install -r requirements.txt
$env:PUBG_AUDIO_DEVICE = "Voicemeeter AUX Input (VB-Audio Voicemeeter AUX VAIO)"
python app.py
```

将 `PUBG_AUDIO_DEVICE` 设为电脑上实际的 Voicemeeter AUX 播放设备名称。可用下列命令查看 SDL 检测到的播放设备：

```powershell
python -c "import pygame; from pygame._sdl2 import audio; pygame.mixer.init(); print(audio.get_audio_device_names(False)); pygame.mixer.quit()"
```

PUBG 在前台时，程序使用 `PUBG_AUDIO_DEVICE` 指定的 Voicemeeter AUX 通道并按住 T 键。PUBG 不在前台时，程序改用 Windows 默认音频设备本机播放，不按 T，方便试听。接口请求结束前会等待音效播放完成。

播放错误会在启动服务的控制台输出异常堆栈和音效文件名。PyCharm 中可在 Run 窗口查看。

## 音效目录

每种事件有自己的文件夹。把一个或多个 MP3 文件放入对应目录，同一事件的每次请求都会随机选一段播放。WAV 也受支持，不需要把 MP3 转换为 WAV。

```text
sounds/
  Headshots/
  Kill/
  Killer/
  Knockedout/
  Knockout/
  MatchStart/
  Revived/
```

## 调用接口

七个 POST 接口分别写在项目根目录的 `api.py` 中。接口无需请求体。打开[接口文档](http://127.0.0.1:8003/docs)可以查看全部接口。

Windows 本机播放时，服务会在音效播放期间按住 PUBG 的 T 键，并在播放结束后松开。请先将 PUBG 的按键说话设置为 T，并保持 PUBG 游戏窗口在前台。窗口不在前台时接口返回 `409`，避免按键输入到其他程序。

也可以在 PowerShell 中调用。将 `Headshots` 替换为其他事件名即可。调用时仍需让 PUBG 保持前台。

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8003/Headshots
```

Windows 上成功播放后会返回事件名、随机选中的音效文件名和播放状态。目录为空时返回 `404`。

## 用 Docker 启动

```powershell
docker build -t pubg-sounds .
docker run --rm -p 127.0.0.1:8003:8003 pubg-sounds
```

Docker 中的接口返回选中的 MP3 或 WAV 文件，不会通过服务器的扬声器播放。由调用端播放返回的音频。
