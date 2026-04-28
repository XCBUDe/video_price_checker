# 视频报价筛查工具

这个仓库当前重点是把项目整理成可纳入 Git 主线、可回退、可打包、对 Windows 用户更稳的交付形态；本轮不改 OCR、Whisper、视频抽帧核心识别逻辑。

## 当前建议分支

- `main` 只接收验证通过的版本
- 治理改造在独立分支进行
- 本次建议分支：`chore/repo-hardening`

## 核心文件

- `launcher.py`：主界面与执行入口
- `installer.py`：初始化脚本
- `install.bat`：Windows 一键安装入口
- `app_config.py`：配置读写与默认值
- `diagnostics.py`：启动自检与日志
- `docs/`：合流和验证文档

## 交付约束

1. 首次使用先运行 `install.bat`
2. `config.json` 不再写死开发机目录
3. 启动与运行日志写入 `logs/app.log`
4. 合流前保留验证记录

## Git 纳管

推荐流程见 [docs/git-workflow.md](docs/git-workflow.md) 和 [docs/verification.md](docs/verification.md)。
