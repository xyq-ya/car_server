import os
import subprocess
import sys
from pathlib import Path

import pygame


def _run_pactl(args):
    try:
        result = subprocess.run(
            ["pactl", *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except FileNotFoundError:
        return None


def _list_sinks():
    output = _run_pactl(["list", "sinks", "short"])
    if not output:
        return []

    sinks = []
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            sinks.append(parts[1])
    return sinks


def _pick_audio_sink():
    sinks = _list_sinks()
    if not sinks:
        return None

    preferred = (
        lambda name: "usb" in name.lower(),
        lambda name: "hdmi" in name.lower(),
        lambda name: "analog" in name.lower() and "platform-sound" not in name.lower(),
    )
    for matcher in preferred:
        for sink in sinks:
            if matcher(sink):
                return sink

    return sinks[0]


def setup_audio_output():
    sink = _pick_audio_sink()
    if not sink:
        print("未找到 PulseAudio 输出设备，将使用系统默认输出")
        return

    _run_pactl(["set-default-sink", sink])
    _run_pactl(["set-sink-volume", sink, "100%"])
    _run_pactl(["set-sink-mute", sink, "0"])
    print(f"音频输出: {sink}")


def play_mp3(file_path):
    setup_audio_output()

    pygame.init()
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=4096)

    try:
        if not file_path.exists():
            raise FileNotFoundError(f"找不到音频文件: {file_path}")

        pygame.mixer.music.load(str(file_path))
        pygame.mixer.music.set_volume(1.0)
        print(f"正在播放: {file_path.name}")

        pygame.mixer.music.play()

        print("播放中... 输入 [P]暂停 / [R]继续 / [Q]停止退出")

        while True:
            command = input("请输入命令: ").strip().lower()

            if command == "p":
                pygame.mixer.music.pause()
                print("已暂停")
            elif command == "r":
                pygame.mixer.music.unpause()
                print("继续播放")
            elif command == "q":
                pygame.mixer.music.stop()
                print("播放停止")
                break
            elif command == "":
                if pygame.mixer.music.get_busy():
                    print("仍在播放...")
                else:
                    print("播放结束")
                    break
            else:
                print("无效命令，请输入 P / R / Q，或直接回车查看状态")

    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        pygame.quit()


if __name__ == "__main__":
    script_dir = Path(__file__).resolve().parent
    mp3_file = script_dir / "1266187847.mp3"
    play_mp3(mp3_file)
