#!/bin/bash
# CVDmanager 一键启动（macOS / Linux）
cd "$(dirname "$0")"

echo "=========================================="
echo "   CVDmanager - CVD 实验数据管理系统"
echo "=========================================="

# 1. 检查 Python3
if ! command -v python3 >/dev/null 2>&1; then
    echo "[错误] 没有检测到 Python3，请先安装 Python 3.10+"
    exit 1
fi

# 2. 首次运行：创建虚拟环境并安装依赖
if [ ! -f ".venv/bin/python" ]; then
    echo "[首次运行] 正在创建独立虚拟环境 .venv ..."
    python3 -m venv .venv || { echo "[错误] 虚拟环境创建失败"; exit 1; }
fi
if ! .venv/bin/python -c "import flask, flask_cors, PIL" 2>/dev/null; then
    echo "[首次运行] 正在安装依赖..."
    .venv/bin/python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple \
        || { echo "[错误] 依赖安装失败，请检查网络"; exit 1; }
fi

# 3. 启动并打开浏览器
echo "正在启动系统，启动成功后浏览器会自动打开；如未打开请手动访问 http://127.0.0.1:5000/"
echo "关闭本窗口即停止系统。"
.venv/bin/python backend/app.py