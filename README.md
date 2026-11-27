# 英文短文 TTS 音频托管

把英文短文提交到 GitHub，自动合成 mp3，通过 GitHub Pages 暴露一个**可读、稳定、可直接引用**的公网地址，填进只接受 URL 的单词/听读类 App。

## 最终形态

对照你给的参考地址：

```
https://files.typewords.cc//sound/article/nce2-1/A%20private%20conversation!.mp3
                              └───┬────┘ └──┬──┘ └───┬───┘ └──────────┬──────────┘
                              固定层级      分组       标题原样保留      空格编码为 %20
```

本项目产出的地址结构与之对齐：

```
提交  articles/nce2-1/A private conversation!.txt
        ↓  约 40 秒
生成  docs/sound/article/nce2-1/A private conversation!.mp3
        ↓  Pages 部署约 1 分钟
得到  https://wps0718.github.io/english-audio/sound/article/nce2-1/A%20private%20conversation!.mp3
```

**地址只由「分组 + 标题」决定，与内容无关。** 改稿重新合成，地址不变，可以放心提前填进 App。

## 目录映射规则

```
articles/<分组>/<标题>.txt   ->   docs/sound/article/<分组>/<标题>.mp3
articles/<标题>.txt          ->   docs/sound/article/<标题>.mp3      （不分组的放根下）
```

- 分组支持多级，如 `articles/nce2-1/xxx.txt`、`articles/nce2/lesson01/xxx.txt`
- 标题原样保留大小写、空格、`!`、`'`、括弧，只有 `/ \ : * ? " < > |` 会被替换成 `-`
- 中文标题可以用，但地址会变成 `%E7%AC%AC...` 这种，可读性差，建议用英文

## 目录结构

```
articles/                      你唯一需要操作的地方
  demo/
    The Habit You Cannot See.txt
docs/                          Pages 站点根目录
  sound/article/               生成的 mp3
  manifest.json                索引：完整地址、字符数、体积
  index.html                   自动生成的试听列表页
scripts/generate.py            合成脚本
.github/workflows/tts.yml      自动化流程
```

## 部署（一次性，约 5 分钟）

1. 在 GitHub 新建一个 **public** 仓库，例如 `english-audio`。
2. 推上去：

   ```bash
   git init -b main
   git add .
   git commit -m "init"
   git remote add origin git@github.com:wps0718/english-audio.git
   git push -u origin main
   ```

3. 仓库 → **Settings → Pages** → Source 选 `Deploy from a branch`，Branch 选 **main**、目录选 **/docs**，保存。
4. **Actions** 标签页 → 若提示未启用则点启用 → 选 `Generate audio` → `Run workflow`。
5. 等 Actions 变绿（约 1 分钟），访问
   `https://wps0718.github.io/english-audio/` 应能看到试听列表页。

> 免费账户 Pages **只支持公开仓库**。音频是公开可访问的，涉及教材原文等版权内容时请自行判断。

## 日常使用

**方式一（手机也能做）**：网页进入 `articles/` → `Add file` → `Create new file` → 文件名写成 `nce2-1/A private conversation!.txt` → 粘贴正文 → `Commit changes`。1–2 分钟后音频就绪。

**方式二**：本地写好文件后 `git push`。

**取地址**：打开 `docs/manifest.json`，`items` 里每条的 `url` 就是完整地址，复制即用；或打开站点首页点「复制地址」。

**强制重合成**：把 `docs/manifest.json` 里对应条目的 `hash` 改成空字符串后提交，或在 Actions 页面手动跑一次。

## 可调参数

改 `.github/workflows/tts.yml` 顶部的 `env`：

| 变量 | 默认 | 说明 |
|---|---|---|
| `TTS_VOICE` | `en-US-AriaNeural` | 女声。男声 `en-US-GuyNeural`，英音 `en-GB-SoniaNeural` |
| `TTS_RATE` | `-10%` | 降速便于精听。`-20%` 更慢，`+0%` 原速 |
| `TTS_MAX_CHARS` | `8000` | 单篇字符上限，超出拒绝处理 |

完整音色列表：`edge-tts --list-voices`。

## 已知限制

- **国内直连 github.io 可能不稳定**。备用 CDN 地址（同一文件，无需额外操作）：
  `https://cdn.jsdelivr.net/gh/wps0718/english-audio@main/docs/sound/article/<分组>/<标题>.mp3`
- **Pages 软上限约 1 GB**、月流量 100 GB。每篇 3 分钟短文约 0.5–2 MB。删掉 `articles/` 里的源文件，脚本会自动移除对应音频，避免无限膨胀。
- **cron 定时任务在仓库 60 天无提交后会被停用**；本方案用 `push` 触发，不受影响。
- `edge-tts` 是社区逆向微软 Edge 朗读接口的项目，**免费、无需 Key**，稳定性依赖微软服务端。若某天集体失败，换 Azure 正式语音服务只需改 `scripts/generate.py` 里的 `synth()` 一处。

## 本地调试

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt    # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # macOS / Linux

.venv/Scripts/python scripts/generate.py
```

产物直接写到 `docs/sound/article/`，`manifest.json` 的 `url` 会退化为相对路径。想看完整地址，模拟 Actions 环境：

```bash
GITHUB_REPOSITORY=wps0718/english-audio .venv/Scripts/python scripts/generate.py
```

生成的内容自动包含空格、感叹号等特殊字符的正确编码，无需手动处理。
