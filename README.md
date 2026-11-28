# 🧪 CVDmanager · CVD 实验数据管理系统

<p>
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-后端-000000?style=flat&logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/uv-依赖管理-DE5FE9?style=flat&logo=astral&logoColor=white" alt="uv">
  <img src="https://img.shields.io/badge/平台-Windows%20%7C%20macOS%20%7C%20Linux-0078D4?style=flat" alt="Platform">
  <img src="https://img.shields.io/badge/数据-100%25%20本地存储-2EA44F?style=flat" alt="Local Data">
</p>

一个面向 CVD（化学气相沉积）实验场景的**本地实验数据管理系统**：以「基底（样品）」为核心，串联基底信息、基底处理、生长程序、生长结果与表征图片（SEM / Raman / AFM），并提供模板、批量导入、表格视图、编辑日志等效率工具。

- 🔒 **完全本地运行**：无需联网、无需注册，数据保存在自己电脑的 `data/` 目录中。
- 🪶 **轻量易部署**：Flask 后端 + 单页前端，使用 [uv](https://docs.astral.sh/uv/) 一键安装依赖。
- 👥 **适合多人各自使用**：每个人克隆仓库后得到独立系统，数据互不影响。

---

## ✨ 功能总览

### 🧫 样品与实验管理
- 📋 **基底（样品）全生命周期记录**：基底信息（类型、品牌、批次、晶圆号、斜切等）、基底处理（划片、清洗、退火、催化剂加载等）、生长程序（设备、温度、气氛、时长等）、生长结果（覆盖度、密度、顺直性等）。
- 🔗 **字段联动逻辑**：例如选择「离子注入」才显示剂量/能量，选择「小喷淋炉」才显示温区/压力等，无关字段自动隐藏，表格中标记为「不适用」。
- 🗂 **模板机制**：常用处理流程可保存为模板，新建基底一键填充；支持编辑模板内容、改名、排序、删除；编辑模板时可选择是否同步到所有已建立的样品（可保留各样品自己的备注）。
- 🌡 **生长参数管理**：生长实验独立编号，支持多基底共用同一生长条件、改绑基底、改名。

### 🖼 表征图片与文件
- 📁 **附件管理**：按基底和表征类型（SEM / Raman / AFM）组织文件，支持拖拽上传、文件夹上传、同名冲突处理。
- 🚀 **批量导入 SEM 图片**：一次框选大量图片，按文件名前的数字编号自动归属到对应样品（如 `898 M1.png` → S898），同名文件自动跳过，不重复导入。
- 🔍 **看图器**：上一张/下一张切换、键盘方向键切换；双击放大、放大后拖动平移、Ctrl+滚轮缩放、右键复位；图片可直接拖入 PPT；每张图可单独填写覆盖度、密度等标注并自动保存。

### 📊 查看与检索
- 🃏 **卡片视图**：每个样品一张卡片，汇总四个板块信息与表征缩略图。
- 📈 **表格视图**：Excel 式全字段表格，支持点击表头排序、自由选择显示/隐藏列、冻结任意列（默认冻结编号列，横向滚动不迷路）。
- 🎛 **字段模板（表格列方案）**：把常用的列组合命名保存，附自动生成的预览图，随时一键切换。
- 🔎 **多维筛选**：按模板分组、生长设备、生长日期区间、任意字段值筛选。

### 🛠 其他
- 📜 **编辑日志**：模板、样品、生长参数的新建与修改自动记录，精确到「哪个字段、从什么改成什么」。
- 📝 **事件记录**：实验过程中的突发事件（如更换试剂）可单独记录并附图。
- 💾 **数据自动备份**：写入 JSON 前自动备份到 `data/backup/`。

---

## 🚀 快速开始（手把手）

以下步骤 Windows / macOS / Linux 通用，命令在终端（Windows 推荐 PowerShell 或 VS Code 内置终端）中执行。

### 1️⃣ 安装 uv

uv 是一个 Python 环境/依赖管理工具，只需安装一次。

- 🪟 **Windows（PowerShell）**：
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- 🍎🐧 **macOS / Linux**：
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

安装完成后**关闭并重新打开终端**，输入 `uv --version` 能显示版本号即成功。

> 💡 官方安装文档（如上述命令失效时查看）：https://docs.astral.sh/uv/getting-started/installation/

### 2️⃣ 下载本项目

方式一（推荐，需要安装 Git）：

```bash
git clone https://github.com/Liu-int99/CVD-Manager.git
cd CVD-Manager
```

方式二（不装 Git）：在 GitHub 仓库页面点击绿色 **Code → Download ZIP**，解压后用终端进入解压后的文件夹。

### 3️⃣ 安装依赖

在项目根目录（能看到 `pyproject.toml` 的那层）执行：

```bash
uv sync
```

uv 会自动创建虚拟环境并安装 Flask 等全部依赖，无需手动配置 Python。

### 4️⃣ 启动系统

```bash
uv run python backend/app.py
```

看到终端输出 `CVD 数据管理系统已启动` 后，用浏览器打开：

🌐 **http://localhost:5000**

即可开始使用。**关闭该终端窗口即停止系统**；下次使用重复本步骤即可。

> ⚠️ 如果提示 5000 端口被占用，说明已有一个实例在运行，直接用浏览器访问即可，或先关闭旧实例。

---

## 📖 日常使用说明

1. ➕ **新建基底**：点击右上角「+ 新建基底」，可从模板一键填充处理流程，再按实际情况微调。
2. 🌡 **新建生长实验**：在样品卡片上点击「+ 新建生长实验」，填写板块三生长参数；多个基底可共用同一生长实验。
3. 🖼 **导入表征图片**：在样品卡片对应表征区域拖拽上传，或使用顶栏「🖼 批量导入SEM图片」按文件名自动归属。
4. ✏️ **填写生长结果**：点击图片缩略图可逐张标注，整体结果在板块四文本中填写。
5. 📊 **表格视图**：顶栏「📋 表格视图」切换全字段表格，可自定义显示列、冻结列、保存列模板。

## 💾 数据在哪、如何备份

所有数据都保存在项目目录下的 **`data/`** 文件夹中：

```
data/
├── bases.json              # 基底信息
├── growths.json            # 生长参数
├── results.json            # 生长结果
├── templates.json          # 基底模板
├── table_templates.json    # 表格字段模板
├── image_annotations.json  # 图片标注
├── events.json             # 事件记录
├── history.json            # 编辑日志
├── attachments/            # 全部图片与文件附件
└── backup/                 # JSON 自动备份
```

📌 **备份 = 复制整个 `data/` 文件夹**。建议定期拷贝到 U 盘或网盘。`data/` 不会被上传到 GitHub，你的实验数据始终留在自己电脑里。

## 🔄 获取更新

如果项目发布了新功能：

- 用 Git 克隆的：在项目目录执行 `git pull`，然后重启系统即可。
- 用 ZIP 下载的：重新下载 ZIP，**只替换 `backend/` 和 `static/` 目录**，保留自己的 `data/` 不动。

---

## 🧰 技术栈与目录结构

- 🐍 后端：Python + Flask（`backend/app.py`），数据以 JSON 文件 + 附件目录形式存储。
- 🎨 前端：原生 HTML / CSS / JavaScript 单页（`static/index.html`），无构建步骤。
- 📦 依赖管理：uv（`pyproject.toml` + `uv.lock`）。

```
CVD-Manager/
├── backend/
│   └── app.py            # Flask 后端，所有 API
├── static/
│   └── index.html        # 前端页面（全部界面与交互）
├── pyproject.toml        # 项目与依赖配置
├── uv.lock               # 依赖锁定文件
└── data/                 # 运行时自动生成的本地数据（不上传）
```

## ❓ 常见问题

**Q：启动后浏览器打不开？**
A：确认终端仍在运行且没有报错；确认访问的是 `http://localhost:5000`；若端口被占用，先关闭其他实例。

**Q：换电脑能迁移数据吗？**
A：可以。把原电脑的 `data/` 文件夹整个复制到新电脑的项目目录下即可。

**Q：多人能同时用同一个系统吗？**
A：本系统按「每人本地独立部署」设计。若需多人共用一份数据，需自行部署到一台电脑/服务器并让其他人访问其局域网 IP，请自行评估数据并发写入风险。

## 📄 License

暂未指定开源协议。如需他人自由使用/修改，建议添加 MIT License。
