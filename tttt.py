#!/usr/bin/env python3
"""
유튜브 영상을 MP3로 변환하는 GUI 프로그램

⚠️ 주의사항:
- 본인이 저작권을 가지고 있거나, 다운로드 및 재배포가 허용된 콘텐츠에만 사용하세요.
- 저작권이 있는 음악/영상을 무단으로 다운로드하는 것은 유튜브 이용약관 및
  저작권법 위반이 될 수 있습니다.

필요 프로그램:
- yt-dlp (파이썬 패키지, 프로그램 실행 시 자동 설치 시도)
- ffmpeg (오디오 변환용, 시스템에 설치되어 있어야 함)
    - Windows: https://ffmpeg.org/download.html 에서 설치 후 PATH 등록
    - Mac: brew install ffmpeg
    - Linux: sudo apt install ffmpeg

실행법:
    python youtube_to_mp3_gui.py
"""

import sys
import os
import re
import subprocess
import threading
import importlib.util
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# 파일명에 사용할 수 없는 문자 (Windows 기준이 가장 엄격하므로 이를 따름)
INVALID_FILENAME_CHARS = r'[\\/:*?"<>|]'


def sanitize_prefix(raw_prefix):
    """접두사에서 파일명에 쓸 수 없는 문자를 제거합니다.
    비어있거나 결과가 빈 문자열이면 None을 반환합니다."""
    if not raw_prefix:
        return None
    cleaned = re.sub(INVALID_FILENAME_CHARS, "", raw_prefix).strip()
    return cleaned if cleaned else None


def ensure_yt_dlp():
    if importlib.util.find_spec("yt_dlp") is None:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--break-system-packages", "-U", "yt-dlp"]
        )


def check_ffmpeg():
    try:
        subprocess.run(
            ["ffmpeg", "-version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


class YoutubeToMp3App:
    def __init__(self, root):
        self.root = root
        self.root.title("유튜브 → MP3 변환기")
        self.root.geometry("560x470")
        self.root.resizable(False, False)

        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")

        # URL 입력
        tk.Label(root, text="유튜브 링크", font=("Malgun Gothic", 10, "bold")).pack(
            anchor="w", padx=20, pady=(20, 4)
        )
        self.url_entry = tk.Entry(root, font=("Malgun Gothic", 10))
        self.url_entry.pack(fill="x", padx=20)
        self.url_entry.bind("<Return>", lambda e: self.on_convert())

        # 파일명 접두사 입력
        tk.Label(root, text="파일명 접두사 (선택, 예: 260717)", font=("Malgun Gothic", 10, "bold")).pack(
            anchor="w", padx=20, pady=(14, 4)
        )
        self.prefix_entry = tk.Entry(root, font=("Malgun Gothic", 10))
        self.prefix_entry.pack(fill="x", padx=20)
        self.prefix_entry.bind("<Return>", lambda e: self.on_convert())

        # 저장 폴더 선택
        folder_frame = tk.Frame(root)
        folder_frame.pack(fill="x", padx=20, pady=(14, 0))
        tk.Label(folder_frame, text="저장 폴더", font=("Malgun Gothic", 10, "bold")).pack(
            anchor="w"
        )
        path_row = tk.Frame(folder_frame)
        path_row.pack(fill="x", pady=4)
        self.folder_label = tk.Label(
            path_row, text=self.output_dir, fg="#555", anchor="w"
        )
        self.folder_label.pack(side="left", fill="x", expand=True)
        tk.Button(path_row, text="변경", command=self.choose_folder).pack(side="right")

        # 음질 선택
        quality_frame = tk.Frame(root)
        quality_frame.pack(fill="x", padx=20, pady=(14, 0))
        tk.Label(quality_frame, text="음질(kbps)", font=("Malgun Gothic", 10, "bold")).pack(
            anchor="w"
        )
        self.quality_var = tk.StringVar(value="192")
        ttk.Combobox(
            quality_frame,
            textvariable=self.quality_var,
            values=["128", "192", "256", "320"],
            state="readonly",
            width=10,
        ).pack(anchor="w", pady=4)

        # 변환 버튼
        self.convert_btn = tk.Button(
            root,
            text="MP3로 변환",
            font=("Malgun Gothic", 11, "bold"),
            bg="#e02f2f",
            fg="white",
            height=2,
            command=self.on_convert,
        )
        self.convert_btn.pack(fill="x", padx=20, pady=20)

        # 상태 로그
        tk.Label(root, text="상태", font=("Malgun Gothic", 10, "bold")).pack(
            anchor="w", padx=20
        )
        self.log_text = tk.Text(root, height=8, state="disabled", bg="#f5f5f5")
        self.log_text.pack(fill="both", expand=True, padx=20, pady=(4, 20))

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir)
        if folder:
            self.output_dir = folder
            self.folder_label.config(text=folder)

    def log(self, message):
        self.log_text.config(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def on_convert(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("입력 필요", "유튜브 링크를 입력해 주세요.")
            return

        if not check_ffmpeg():
            messagebox.showerror(
                "ffmpeg 없음",
                "ffmpeg가 설치되어 있지 않습니다.\n"
                "Windows: https://ffmpeg.org/download.html\n"
                "Mac: brew install ffmpeg\n"
                "Linux: sudo apt install ffmpeg",
            )
            return

        prefix = sanitize_prefix(self.prefix_entry.get())

        self.convert_btn.config(state="disabled", text="변환 중...")
        thread = threading.Thread(
            target=self.run_download, args=(url, prefix), daemon=True
        )
        thread.start()

    def run_download(self, url, prefix=None):
        try:
            ensure_yt_dlp()
            import yt_dlp

            quality = self.quality_var.get()
            os.makedirs(self.output_dir, exist_ok=True)

            filename_prefix = f"{prefix}" if prefix else ""

            ydl_opts = {
                "format": "bestaudio/best",
                "outtmpl": f"{self.output_dir}/{filename_prefix}%(title)s.%(ext)s",
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": quality,
                    }
                ],
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "progress_hooks": [self.progress_hook],
            }

            self.log(f"▶ 다운로드 시작: {url}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                title = info.get("title", "파일")

            final_name = f"{filename_prefix}{title}"
            self.log(f"✅ 완료: {final_name}.mp3")
            self.root.after(
                0,
                lambda: messagebox.showinfo(
                    "완료", f"'{final_name}.mp3' 변환이 완료되었습니다.\n저장 위치: {self.output_dir}"
                ),
            )
        except Exception as e:
            self.log(f"❌ 실패: {e}")
            self.root.after(0, lambda: messagebox.showerror("오류", str(e)))
        finally:
            self.root.after(
                0, lambda: self.convert_btn.config(state="normal", text="MP3로 변환")
            )

    def progress_hook(self, d):
        if d["status"] == "downloading":
            percent = d.get("_percent_str", "").strip()
            self.log(f"다운로드 중... {percent}")
        elif d["status"] == "finished":
            self.log("다운로드 완료, MP3로 변환 중...")


if __name__ == "__main__":
    root = tk.Tk()
    app = YoutubeToMp3App(root)
    root.mainloop()
