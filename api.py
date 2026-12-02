import os
import random
import sys
import logging
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse


router = APIRouter()
sounds_dir = Path(__file__).resolve().parent / "sounds"
playback_lock = Lock()
active_audio_device_name = object()
logger = logging.getLogger("uvicorn.error")
is_windows = sys.platform == "win32"
audio_device_name = os.getenv("PUBG_AUDIO_DEVICE") or None
sound_response_class = JSONResponse if is_windows else FileResponse
sound_response_model = dict[str, str] if is_windows else None
sound_responses = (
    {}
    if is_windows
    else {
        200: {
            "content": {
                "audio/mpeg": {},
                "audio/wav": {},
            }
        }
    }
)

if is_windows:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    )
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    )
    kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    user32.keybd_event.argtypes = (
        wintypes.BYTE,
        wintypes.BYTE,
        wintypes.DWORD,
        ctypes.c_size_t,
    )

    def is_pubg_foreground() -> bool:
        window = user32.GetForegroundWindow()
        if not window:
            return False

        process_id = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(process_id))
        process = kernel32.OpenProcess(0x1000, False, process_id.value)
        if not process:
            return False

        try:
            image_path = ctypes.create_unicode_buffer(260)
            path_length = wintypes.DWORD(len(image_path))
            found = kernel32.QueryFullProcessImageNameW(
                process,
                0,
                image_path,
                ctypes.byref(path_length),
            )
            return found and Path(image_path.value).name.lower() == "tslgame.exe"
        finally:
            kernel32.CloseHandle(process)

    def set_ptt_key(pressed: bool) -> None:
        key_up = 0x0002 if not pressed else 0
        user32.keybd_event(ord("T"), 0, key_up, 0)


def play_sound(event: str) -> dict[str, str] | FileResponse:
    global active_audio_device_name

    event_dir = sounds_dir / event
    sound_files = (
        sorted(
            path
            for path in event_dir.iterdir()
            if path.is_file() and path.suffix.lower() in {".mp3", ".wav"}
        )
        if event_dir.is_dir()
        else []
    )
    if not sound_files:
        raise HTTPException(status_code=404, detail=f"{event} 目录中没有 MP3 或 WAV 音效")

    sound_path = random.choice(sound_files)
    logger.info("event_received event=%s file=%s", event, sound_path.name)
    if not is_windows:
        media_type = "audio/mpeg" if sound_path.suffix.lower() == ".mp3" else "audio/wav"
        return FileResponse(sound_path, media_type=media_type, filename=sound_path.name)

    pubg_foreground = is_pubg_foreground()
    selected_device = audio_device_name if pubg_foreground else None
    if not pubg_foreground:
        logger.info("pubg_not_foreground fallback=default_output event=%s", event)

    try:
        import pygame
    except ImportError as error:
        logger.exception("pygame_ce_missing event=%s file=%s", event, sound_path.name)
        raise HTTPException(status_code=500, detail="播放音效需要安装 pygame-ce") from error

    try:
        with playback_lock:
            if (
                pygame.mixer.get_init() is None
                or active_audio_device_name != selected_device
            ):
                if pygame.mixer.get_init() is not None:
                    pygame.mixer.quit()
                pygame.mixer.init(devicename=selected_device)
                active_audio_device_name = selected_device

            if pubg_foreground:
                set_ptt_key(True)
            try:
                logger.info(
                    "playback_start event=%s file=%s device=%s pubg_foreground=%s",
                    event,
                    sound_path.name,
                    selected_device or "default",
                    pubg_foreground,
                )
                pygame.mixer.music.load(str(sound_path))
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(30)
                logger.info("playback_complete event=%s file=%s", event, sound_path.name)
            finally:
                if pubg_foreground:
                    set_ptt_key(False)
    except pygame.error as error:
        logger.exception(
            "pygame_playback_failed event=%s file=%s device=%s",
            event,
            sound_path.name,
            selected_device or "default",
        )
        raise HTTPException(status_code=500, detail=f"播放失败：{error}") from error
    except Exception as error:
        logger.exception(
            "audio_playback_unhandled_error event=%s file=%s",
            event,
            sound_path.name,
        )
        raise HTTPException(status_code=500, detail=f"播放失败：{error}") from error

    return {"event": event, "sound": sound_path.name, "status": "played"}


@router.post(
    "/Headshot",
    summary="随机播放爆头语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def headshot() -> dict[str, str] | FileResponse:
    return play_sound("Headshot")


@router.post(
    "/Kill",
    summary="随机播放击杀语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def kill() -> dict[str, str] | FileResponse:
    return play_sound("Kill")


@router.post(
    "/Killer",
    summary="随机播放被击杀语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def killer() -> dict[str, str] | FileResponse:
    return play_sound("Killer")


@router.post(
    "/Knockedout",
    summary="随机播放被击倒语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def knockedout() -> dict[str, str] | FileResponse:
    return play_sound("Knockedout")


@router.post(
    "/Knockout",
    summary="随机播放击倒敌人语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def knockout() -> dict[str, str] | FileResponse:
    return play_sound("Knockout")


@router.post(
    "/MatchStart",
    summary="随机播放比赛开始语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def match_start() -> dict[str, str] | FileResponse:
    return play_sound("MatchStart")


@router.post(
    "/Revived",
    summary="随机播放复活语音",
    response_class=sound_response_class,
    response_model=sound_response_model,
    responses=sound_responses,
)
def revived() -> dict[str, str] | FileResponse:
    return play_sound("Revived")
