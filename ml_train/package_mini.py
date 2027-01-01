"""Build the portable Mini ZIP from the same executable and worker as setup."""
import io
from pathlib import Path
import runpy
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "ChatRoute-3.3.0-Mini-windows-x64.zip"
NOTES = r"""Chat Route Mini 3.3.0 · Windows x64

请将全部文件解压到单独的空目录，再双击 ChatRoute.exe。不要解压到完整版的安装目录。
需要 Codex 桌面端、.NET Framework 4.8 和 Python 3.11。这个便携包不内置 Python。
程序从 %LOCALAPPDATA%\Programs\Python\Python311\python.exe 启动解释器。

本包未签名。请先核对发布页提供的 SHA-256。启动前请从托盘退出已运行的 Chat Route。
完整版用户可直接在托盘选择“轻量分类器（离线）”。

Mini 在本机分析草稿和当前面板最近至多 4 条用户消息，不调用 GPT。Mini 在主对话中还会按需只读本地会话索引和记录，核对标题和近期用户消息，匹配成功后参考上一轮已完成的助手回复。匹配不明确或处于侧边对话时，只使用面板上下文。
浮窗出现后可按 Tab 尝试采纳，原稿保留，程序不会自动发送。发送前请核对目标对话及草稿。
以【继续】或【本地】开头可跳过提醒。可从托盘暂停或退出。程序不设置开机自启。

"""


def main():
    pack = runpy.run_path(str(ROOT / "ml_train/build_mini.py"))["pack"]
    worker = (ROOT / "preview/mini_worker.pyz").read_bytes()
    with zipfile.ZipFile(io.BytesIO(worker)) as code:
        if code.namelist() != ["__main__.py"] or code.testzip() is not None:
            raise ValueError("Invalid Mini worker")
    notes = NOTES + (ROOT / "LICENSE").read_text(encoding="utf-8-sig")
    files = {
        "ChatRoute.exe": (ROOT / "preview/ChatRoute.next.exe").read_bytes(),
        "mini_worker.pyz": worker,
        "README.txt": notes.encode("utf-8-sig"),
    }
    data = pack(files)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.namelist() != list(files) or any(
                archive.read(name) != content for name, content in files.items()):
            raise ValueError("Mini package verification failed")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(data)
    print(OUT.name, len(data), "bytes")


if __name__ == "__main__":
    main()
