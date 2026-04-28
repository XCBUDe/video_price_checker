import os
import subprocess
import winreg

from app_config import APP_NAME, BASE_DIR, find_ffmpeg, load_config, save_config
from diagnostics import format_checks, run_startup_checks, setup_logging

logger = setup_logging()


def check_vcredist():
    keys_to_check = [
        r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64",
        r"SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64",
    ]
    for key_path in keys_to_check:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path)
            installed, _ = winreg.QueryValueEx(key, "Installed")
            if installed == 1:
                return True
        except (FileNotFoundError, OSError):
            continue
    return False


def ensure_vcredist():
    vcredist_path = os.path.join(BASE_DIR, "redist", "vc_redist.x64.exe")
    if check_vcredist():
        print("[完成] Visual C++ 运行库已就绪。")
        return

    if os.path.exists(vcredist_path):
        print("[提示] 正在安装 Visual C++ 运行库（首次安装需要）...")
        ret = subprocess.run([vcredist_path, "/install", "/quiet", "/norestart"], capture_output=True, check=False)
        if ret.returncode in (0, 3010):
            print("[完成] Visual C++ 运行库安装成功。")
        else:
            print(f"[警告] VC++ 运行库安装返回码：{ret.returncode}，如程序无法启动请联系工具提供方。")
        return

    print("[提示] 未检测到 Visual C++ 运行库，且交付包中无离线安装包。")
    print("  如果程序启动时报错，请联系工具提供方。")


def main():
    print("=" * 60)
    print(f"{APP_NAME} - 初始化程序")
    print("=" * 60)

    checks = run_startup_checks()
    print(format_checks(checks))
    logger.info("Startup checks\n%s", format_checks(checks))

    ensure_vcredist()

    config = load_config()
    config["ffmpeg_path"] = config.get("ffmpeg_path") or find_ffmpeg() or ""
    config = save_config(config)

    print()
    print("=" * 60)
    if config["ffmpeg_path"]:
        print(f"[完成] ffmpeg 路径：{config['ffmpeg_path']}")
    else:
        print("[警告] 未找到 ffmpeg，请在程序界面的路径设置中手动指定。")
    print(f"[完成] 配置文件已生成：{os.path.join(BASE_DIR, 'config.json')}")
    print(f"[完成] 日志目录已创建：{config['log_dir']}")
    print()
    print(f"  安装完成！现在可以双击 {APP_NAME}.exe 启动程序。")
    print("=" * 60)


if __name__ == "__main__":
    main()
