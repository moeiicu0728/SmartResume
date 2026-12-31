"""仅在用户本机交互终端中运行，不接收网页传来的账号、命令、消息或联系人。"""
import os
import re
import subprocess
import sys
from pathlib import Path


def call(exe, *args):
    # CLI 自行管理登录。消息只在此终端显示，禁止重定向给业务服务。
    result = subprocess.run([exe, *args], shell=False, timeout=45, check=False)
    if result.returncode:
        raise RuntimeError("命令未正常结束")


def follow(exe, run=call, ask=input):
    print("BOSS 直聘 · 本地第三方工具。请确认登录的是你自己的账号。")
    mode = ask("1 查看未回复消息    2 选择会话并发送平台附件    其他键退出\n").strip()
    if mode == "1":
        run(exe, "unread", "-n", "20")
        return
    if mode != "2":
        return
    run(exe, "messages", "-n", "20")
    contact = ask("输入目标会话的 friendId，留空取消。\n").strip()
    if not re.fullmatch(r"[1-9][0-9]{0,18}", contact):
        return
    run(exe, "chat-history", contact, "-n", "5")
    print("请核对招聘方和岗位，并先在 BOSS 直聘确认当前附件是要发送的版本。")
    print("本操作不会上传智历的本地 PDF。只发送一次，返回后请在平台核对结果，再手动更新跟进进度。")
    confirm = ask(f"确认对外发送请完整输入「发送 {contact}」，其他输入取消。\n")
    if confirm.strip() == f"发送 {contact}":
        run(exe, "send-resume", contact)


if __name__ == "__main__":
    path = Path(os.environ.get("SMARTRESUME_GEEK_EXE", ""))
    if (not sys.stdin.isatty() or not sys.stdout.isatty() or not path.is_absolute()
            or path.name.lower() != "geek.exe" or not path.is_file() or str(path).startswith("\\\\")):
        sys.exit("仅支持本地终端和显式配置的 geek.exe")
    try:
        follow(path)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        print("CLI 未正常结束，请去平台核对实际状态。不会自动重试。")
    except (EOFError, KeyboardInterrupt):
        sys.exit(1)
    input("按回车关闭窗口。")
