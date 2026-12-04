#!/bin/bash
# CVDmanager 一键更新（macOS / Linux）
cd "$(dirname "$0")"

echo "=========================================="
echo "   CVDmanager 一键更新"
echo "=========================================="
echo "更新只替换代码，data 文件夹里的实验数据不受影响。"
echo "更新前建议先关闭正在运行的系统。"
echo

if [ -d ".git" ] && command -v git >/dev/null 2>&1; then
    echo "正在从 GitHub 拉取最新代码..."
    if git pull; then
        if [ -f ".venv/bin/python" ]; then
            echo "正在同步依赖..."
            .venv/bin/python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        fi
        echo "✅ 更新完成！运行 ./启动.sh 即可使用新版。"
        exit 0
    fi
    echo "[提示] 在线更新失败（通常是网络连不上 GitHub）。"
fi

cat <<'EOF'
==========================================
 可以改用手动更新（1 分钟搞定）：
 1. 下载代码包：
    https://github.com/Liu-int99/CVD-Manager
    （Code -> Download ZIP）
 2. 解压 ZIP，把其中的代码文件和文件夹复制到本文件夹并覆盖
    （包括 backend、static、启动脚本等）
 3.【不要删除】本文件夹里的 data 和 .venv！
    data 是实验数据，.venv 是已装好的运行环境
 4. 运行 ./启动.sh 继续使用
==========================================
EOF
