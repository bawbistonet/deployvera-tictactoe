# 井字棋网页小游戏 + 容器实测配置页

只用 Python 标准库的网页小游戏（你执 X，电脑执 O），容器化部署。

- `/` 井字棋小游戏
- `/config` 容器实测配置页（CPU、内存、负载、磁盘、系统、运行时间、出口公网 IP 等实时测量；只显示指标，无凭据）
- `/api/config` 同一测量的 JSON 版本
- `/healthz` 健康检查 `{"ok": true}`

本地运行：`PORT=8000 python3 app.py`，浏览器打开 `http://localhost:8000/`。

部署说明：应用监听 `0.0.0.0:$PORT`，带 `Dockerfile`（python:3.12-slim），无第三方依赖。
