"""
Chrome CDP 浏览器生命周期管理
—— 启动、连接、关闭，所有爬虫共享
路径和端口从 config 读取，支持其他用户配置
"""
import subprocess
import asyncio
from pathlib import Path


def _get_config():
    """延迟导入 config 避免循环引用"""
    from config import get_settings
    return get_settings()


def get_chrome_path() -> str:
    """获取 Chrome 路径"""
    return _get_config().chrome_path


def get_cdp_port() -> int:
    """获取 CDP 端口"""
    return _get_config().chrome_cdp_port


def get_user_data_dir() -> Path:
    """获取用户数据目录"""
    cfg = _get_config()
    if cfg.chrome_user_data_dir:
        return Path(cfg.chrome_user_data_dir)
    # 默认：项目根目录下 .browser_data
    _BASE = Path(__file__).resolve().parent.parent.parent.parent  # api_server/ -> 跨境电商/
    return _BASE / ".browser_data"


def is_headless() -> bool:
    """是否无头模式"""
    return _get_config().chrome_headless


def start_chrome() -> subprocess.Popen:
    """启动原生 Chrome（CDP 远程调试模式），返回进程句柄"""
    user_data_dir = get_user_data_dir()
    user_data_dir.mkdir(parents=True, exist_ok=True)

    port = get_cdp_port()
    chrome_path = get_chrome_path()
    args = [
        chrome_path,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        "--no-first-run",
    ]
    if is_headless():
        args.append("--headless=new")
    else:
        args.append("--start-maximized")

    proc = subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc


def stop_chrome(proc: subprocess.Popen):
    """关闭 Chrome"""
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()


def get_cdp_url() -> str:
    """返回 CDP 连接地址"""
    return f"http://localhost:{get_cdp_port()}"


def clear_browser_data():
    """清空浏览器持久化数据（登录态等）"""
    import shutil
    user_data_dir = get_user_data_dir()
    if user_data_dir.exists():
        shutil.rmtree(str(user_data_dir))


def get_browser_status() -> dict:
    """检查浏览器配置和连接状态"""
    import socket
    cfg = _get_config()
    result = {
        "chrome_path": cfg.chrome_path,
        "cdp_port": cfg.chrome_cdp_port,
        "headless": cfg.chrome_headless,
        "user_data_dir": str(get_user_data_dir()),
        "cdp_connected": False,
        "chrome_path_exists": Path(cfg.chrome_path).exists(),
    }
    # 检查 CDP 端口是否在监听
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect(("localhost", cfg.chrome_cdp_port))
        s.close()
        result["cdp_connected"] = True
    except Exception:
        pass

    return result
