# 自动宣传视频 MVP

一个可本地运行的"脚本生成 → 素材自动匹配 → 人工审核 → 发布包"原型。
全部使用 Python 标准库实现，不依赖第三方包；LLM 走 OpenAI 兼容接口（DeepSeek / 豆包 / 通义 / OpenAI 均可）。

## 目录结构

```text
mvp/
├─ materials/            # 素材文件目录（视频/图片/文档，按需放入）
├─ output/
│  ├─ scripts/           # 生成的脚本 JSON
│  ├─ review/            # 待审核包
│  └─ publish_ready/     # 审核通过后的发布包（n8n/上传器从这里取）
├─ materials.csv         # 素材元数据表（人手动维护的核心）
├─ config.py             # 配置读取（.env）
├─ materials.py          # 素材库读写
├─ llm.py                # OpenAI 兼容 LLM 调用
├─ scriptgen.py          # 脚本生成（真实 API + 离线 Mock）
├─ matcher.py            # 素材自动匹配（标签/关键词打分）
├─ packages.py           # 审核队列
├─ cli.py                # 命令行入口
├─ server.py             # 简易 HTTP 服务（供 n8n 调用）
├─ publisher_sau.py      # 发布适配层：审核通过 → social-auto-upload 上传
├─ publisher_sau.config.example.json  # 发布配置模板（账号映射等）
├─ setup_sau.ps1         # social-auto-upload 一键安装脚本
├─ n8n_workflow.json     # n8n 工作流导入模板
├─ .env.example          # 环境变量示例（复制为 .env 填写）
└─ test_smoke.py         # 离线自测
```

## 快速开始

```powershell
# 0. 新电脑初始化（一键）：检查 Python/浏览器 → 装依赖 → 改配置 → 自测
powershell -ExecutionPolicy Bypass -File .\mvp\init_new_machine.ps1

# 1. 配置 LLM（可选：不配置也能跑通流程，会使用 Mock 脚本）
Copy-Item mvp\.env.example mvp\.env
# 编辑 mvp\.env 填入 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL

# 2. 离线自测（不联网）
.\mvp\run.ps1 test
# 或：python mvp\test_smoke.py

# 3. 生成脚本
.\mvp\run.ps1 gen-script --topic "食品包装袋生产线" --duration 30 --platforms douyin bilibili wechat

# 4. 由脚本构建待审包（自动匹配素材）
.\mvp\run.ps1 build --script output\scripts\<刚才的文件名>.json

# 5. 查看审核队列，人工通过
.\mvp\run.ps1 list-packages
.\mvp\run.ps1 review --id pkg-xxxx --action approve

# 6. 审核通过后，发布包出现在 output\publish_ready\，供 n8n 分发
```

> 素材管理：`.\mvp\run.ps1 init` 初始化目录；`.\mvp\run.ps1 add --path ... --type video --tags "车间,产线"` 添加素材；`.\mvp\run.ps1 list` / `search --keyword 质检` 查看。

> Windows 控制台提示：在 PowerShell 里直接传中文参数可能因 GBK 编码对不上而搜不到（这是终端编码问题，不是程序问题）。
> 建议统一在 `run.ps1` 中运行命令，或在 `mvp/.env` 配置完成后通过 HTTP 服务（n8n）传参。

## 接入 n8n

1. 启动本地服务：`python mvp\server.py`（默认 127.0.0.1:8765）
   或：`.\mvp\run.ps1 server`
2. 在 n8n 中导入 `mvp\n8n_workflow.json`
3. 把 HTTP Request 节点的 URL 改为你的服务地址（局域网/云服务器部署后替换）

服务端点：

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /generate | 输入 `{"topic": "...", "duration": 30, "platforms": [...]}`，返回脚本 |
| POST | /build | 输入 `{"script": {...}}`，生成待审包 |
| GET | /review | 列出待审包 |
| POST | /approve | 输入 `{"id": "pkg-xxx", "action": "approve"}` 或 `"reject"` |

## 自动发布（接入 social-auto-upload）

发布是"人工审核通过之后"的最后一步。审核通过产生的发布包在 `output/publish_ready/`，
由 `publisher_sau.py` 交给 social-auto-upload 上传（抖音/B站/视频号/快手/小红书/YouTube）。

### 安装（只需一次）

```powershell
# 1. 安装 social-auto-upload 环境（虚拟环境 + 依赖 + Chromium，需联网）
.\mvp\setup_sau.ps1

# 2. 填写发布配置
Copy-Item mvp\publisher_sau.config.example.json mvp\publisher_sau.config.json
# 编辑：sau_python 路径、各平台账号名（key 为 douyin/bilibili/wechat/kuaishou/xiaohongshu/youtube）

# 3. 每个平台扫码登录一次（会生成 cookies\<platform>_<account>.json）
& D:\autovideomaking\third_party\social-auto-upload\.venv\Scripts\python.exe `
  D:\autovideomaking\third_party\social-auto-upload\sau_cli.py douyin login --account my_factory_douyin
```

### 发布流程

```powershell
# 1. 成片出来后，把视频/封面路径回填到发布包
.\mvp\run.ps1 tag-video --bundle pkg-xxx_douyin.json --video output\成片.mp4 --cover output\封面.png

# 2. 预览将执行的命令（不会真的上传）
.\mvp\run.ps1 publish --all --dry-run

# 3. 正式发布（单个或全部）
.\mvp\run.ps1 publish --bundle pkg-xxx_douyin.json
.\mvp\run.ps1 publish --all
```

说明：

- 定时发布：在 `publisher_sau.config.json` 里填 `"schedule": "2026-08-14 21:30"`（格式 `YYYY-MM-DD HH:MM`），留空立即发布；
- 发布成功会在发布包旁生成 `.published` 标记，避免重复发布；
- B站需要 `bilibili_tid`（分区 ID，默认 249 科技）；视频号可选 `tencent_draft: true` 存草稿不直接发布；
- 平台改版可能导致 social-auto-upload 失效，发布失败时检查它的 GitHub issue 和更新；
- 该工具基于浏览器模拟，账号有风控风险：建议先用小号/测试号跑通，主号谨慎。

## 本地环境适配说明（本机已验证）

本机没有 Chrome，也没有下载 patchright Chromium（网络受限），因此：

1. 安装脚本已补装 `patchright`、`opencv-python`、`segno`（requirements.txt 缺失、pyproject.toml 声明）；
2. 对上游 4 个上传器（douyin/ks/xiaohongshu/youtube）做了最小修改：浏览器 channel 改为
   读取 `SAU_BROWSER_CHANNEL` 环境变量（默认 `chromium`，本机设为 `msedge` 复用已安装的 Edge）；
   tencent 上传器原本就支持 `LOCAL_CHROME_PATH` 指向本机浏览器；
3. `conf.py` 中 `LOCAL_CHROME_PATH` 指向本机 Edge；
4. 抖音登录使用 `login_douyin.py`（稳定版：自动点击入口、等待扫码/验证码、保存 cookie），
   绕过上游登录轮询中引用未定义变量的 bug；
5. 抖音发布时的短信验证码：CLI 会读取 `verify_code.txt`（项目根目录），
   建议用 `Set-Content -Encoding utf8NoBOM` 写入（避免 BOM 字符）。

### 2026-08-13 实测结论（抖音 + 视频号均真实发布成功）

- **抖音**：登录（扫码+短信二次认证）→ 上传 → 定时发布成功（"视频发布成功"）；
- **视频号**：微信扫码登录 → 上传 → 直接发布成功（内容管理可见，首页"视频 1"）；
- **B站**：扫码登录 → 上传 → 提交成功（返回 aid/BV 号）；
- **视频格式要求**：视频号不接受 OpenCV `mp4v` 编码的视频（上传后"发表"按钮永远禁用），
  必须用 **H.264 + AAC** 的 MP4。可用 `pip install imageio-ffmpeg` 后调用其自带 ffmpeg 生成；
- **视频号"保存草稿"模式**：上游代码点击保存草稿后会弹出"切换视频号"对话框且不跳转，
  导致流程卡住；直接"发表"模式正常。草稿模式如需使用，需要额外处理该弹窗；
- **视频号发布页**：直接访问 `post/create` 会被重定向回首页，必须先点页面上的"发表视频"按钮
  （上游 uploader 已处理，CLI 正常）；
- **沙盒网络**：抖音/视频号页面在受限网络下会 `ERR_NETWORK_ACCESS_DENIED` 或 cookie 校验误判，
  真实发布操作必须在非受限环境执行。

### B站特殊说明（独立二进制不可用时）

social-auto-upload 的 B站上传依赖 GitHub 分发的独立 biliup 二进制；GitHub 不可达时，
本仓库提供两个替代驱动：

- `login_bilibili.py <account>`：直接调用 B站 passport 扫码登录接口（需带浏览器请求头，
  否则返回 412 反爬拦截），二维码保存为 `cookies/bilibili_<account>_qrcode.png`；
- `upload_bilibili.py <account> <video> <title> <desc> [tags...]`：用 pip 版 biliup 上传，
  并强制走**网页端投稿 API**（旧客户端 API 已停用，返回 21590）；
  稿件为**原创**（转载必须填来源）。

## 说明与边界（MVP 范围）

- 素材匹配目前是**标签/关键词打分**，后续可升级为向量语义检索（Milvus/Qdrant）；
- 视频生成（小云雀/Seedance）、各平台发布器不在本 MVP 内，发布包 JSON 是给上传器/n8n 的标准输入；
- 审核是"人"的环节：`approve` 必须由人工触发，AI 不自动发布。
