#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 articles/ 下的英文短文合成 mp3，产出可直接引用的公网音频地址。

目录映射：
    articles/<分组>/<标题>.txt
        ->  docs/sound/article/<分组>/<标题>.mp3
        ->  https://<owner>.github.io/<repo>/sound/article/<分组>/<标题>.mp3

文件名保留原始标题（空格、感叹号等原样保留），只替换 URL 路径里非法或
会引起歧义的字符，目的是让地址本身可读、可长期引用。
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

try:
    import edge_tts
except ImportError:
    sys.exit("缺少依赖，请先执行：pip install edge-tts")

# ---------------------------------------------------------------- 常量

ROOT = Path(__file__).resolve().parent.parent
ARTICLES_DIR = ROOT / "articles"
DOCS_DIR = ROOT / "docs"
AUDIO_SUBDIR = Path("sound") / "article"  # 与示例站保持一致的路径层级
AUDIO_ROOT = DOCS_DIR / AUDIO_SUBDIR
MANIFEST_PATH = DOCS_DIR / "manifest.json"
INDEX_PATH = DOCS_DIR / "index.html"

VOICE = os.getenv("TTS_VOICE", "en-US-AriaNeural")
RATE = os.getenv("TTS_RATE", "-10%")
MAX_CHARS = int(os.getenv("TTS_MAX_CHARS", "8000"))

# 允许出现在 URL 路径里的字符；其余一律替换成连字符
ILLEGAL = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
FALLBACK_NAME = "untitled"

REPO_SLUG = os.getenv("GITHUB_REPOSITORY", "")
if REPO_SLUG and "/" in REPO_SLUG:
    _owner, _repo = REPO_SLUG.split("/", 1)
    PUBLIC_BASE = f"https://{_owner.lower()}.github.io/{_repo}"
else:
    PUBLIC_BASE = ""


# ---------------------------------------------------------------- 文本处理


def clean_text(raw: str) -> str:
    """去掉 Markdown 标记与多余空行，避免把符号念出来。"""
    text = re.sub(r"```.*?```", " ", raw, flags=re.S)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"[*_`>]+", "", text)
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def safe_name(name: str) -> str:
    """保留可读性，只把路径非法字符换成连字符。"""
    cleaned = ILLEGAL.sub("-", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = FALLBACK_NAME
    # Windows 单段文件名上限 255，留出 .mp3 与分组余量
    return cleaned[:120]


def to_url(segments: list[str]) -> str:
    """把路径段拼成可直接引用的 URL，空格转 %20，保留 ! ' ( ) 等可读字符。"""
    safe = "/!$&()*+,;=:@"
    encoded = "/".join(quote(seg, safe=safe) for seg in segments)
    return f"{PUBLIC_BASE}/{encoded}" if PUBLIC_BASE else encoded


# ---------------------------------------------------------------- 采集


def collect() -> list[dict]:
    """遍历 articles/，返回 [{group, title, path}]，支持多级分组。"""
    if not ARTICLES_DIR.is_dir():
        return []
    found: list[dict] = []
    for path in sorted(ARTICLES_DIR.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix == "":
            hint = path.relative_to(ARTICLES_DIR).as_posix()
            print(f"  [warn] {hint} 没有扩展名，已按文章处理（建议命名为 .txt 更清晰）")
        elif path.suffix.lower() not in {".txt", ".md"}:
            hint = path.relative_to(ARTICLES_DIR).as_posix()
            print(f"  [warn] 忽略 {hint}：不支持的扩展名 {path.suffix}")
            continue
        rel = path.relative_to(ARTICLES_DIR)
        parents = [safe_name(p) for p in rel.parent.parts]
        found.append(
            {
                "group": "/".join(parents),
                "title": safe_name(rel.stem),
                "path": path,
            }
        )
    return found


# ---------------------------------------------------------------- 合成


async def synth(text: str, mp3_path: Path) -> None:
    """流式拉取音频并落盘。"""
    communicate = edge_tts.Communicate(text, VOICE, rate=RATE)
    with open(mp3_path, "wb") as fh:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                fh.write(chunk["data"])


# ---------------------------------------------------------------- 索引页


def build_index(items: dict) -> None:
    """生成极简列表页，方便试听与复制地址。"""
    rows = []
    for key, meta in sorted(items.items(), key=lambda kv: (kv[1]["group"], kv[1]["title"])):
        title = html.escape(meta["title"])
        group = html.escape(meta["group"] or "未分组")
        url = html.escape(meta["url"])
        rows.append(
            f'<tr><td class="g">{group}</td>'
            f'<td class="t">{title}</td>'
            f'<td><audio controls preload="none" src="{url}"></audio></td>'
            f'<td><button data-url="{url}">复制地址</button></td></tr>'
        )

    body = "\n".join(rows) if rows else '<tr><td colspan="4">暂无音频</td></tr>'
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    doc = f"""<!DOCTYPE html>
<html lang="zh"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>英文短文音频</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font: 15px/1.6 -apple-system,system-ui,"Segoe UI",sans-serif;
         margin: 0; padding: 24px 16px; max-width: 980px; }}
  h1 {{ font-size: 20px; font-weight: 600; margin: 0 0 4px; }}
  p.meta {{ margin: 0 0 20px; opacity: .55; font-size: 13px; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid rgba(128,128,128,.25); }}
  th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .04em; opacity: .55; }}
  td.g {{ white-space: nowrap; opacity: .7; font-size: 13px; }}
  td.t {{ font-weight: 500; }}
  audio {{ width: 240px; height: 32px; }}
  button {{ font-size: 12px; padding: 4px 10px; border-radius: 6px; cursor: pointer;
            border: 1px solid rgba(128,128,128,.4); background: transparent; color: inherit; }}
  button:active {{ opacity: .6; }}
</style></head>
<body>
<h1>英文短文音频</h1>
<p class="meta">共 {len(items)} 条 · 更新于 {stamp}</p>
<table><thead><tr><th>分组</th><th>标题</th><th>试听</th><th>地址</th></tr></thead>
<tbody>
{body}
</tbody></table>
<script>
document.querySelectorAll('button[data-url]').forEach(function (b) {{
  b.addEventListener('click', function () {{
    navigator.clipboard.writeText(b.dataset.url).then(function () {{
      var old = b.textContent; b.textContent = '已复制';
      setTimeout(function () {{ b.textContent = old; }}, 1200);
    }});
  }});
}});
</script>
</body></html>
"""
    INDEX_PATH.write_text(doc, encoding="utf-8")


# ---------------------------------------------------------------- 主流程


def main() -> int:
    AUDIO_ROOT.mkdir(parents=True, exist_ok=True)

    prev = {"items": {}}
    if MANIFEST_PATH.is_file():
        try:
            prev = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print("[warn] manifest.json 损坏，按空清单处理")

    old_items: dict = prev.get("items", {})
    new_items: dict = {}
    articles = collect()

    if not articles:
        print("articles/ 下没有 .txt 或 .md 文件，仅重建索引页。")

    print(f"发现 {len(articles)} 篇文章 | 音色 {VOICE} | 语速 {RATE}")
    generated, skipped, failed = [], [], []

    for art in articles:
        src: Path = art["path"]
        raw = src.read_text(encoding="utf-8", errors="replace")
        text = clean_text(raw)
        if not text:
            print(f"  [skip] {src.name} 内容为空")
            skipped.append(src.name)
            continue
        if len(text) > MAX_CHARS:
            print(f"  [skip] {src.name} 超过 {MAX_CHARS} 字符，请拆分")
            failed.append(src.name)
            continue

        group, title = art["group"], art["title"]
        key = f"{group}/{title}" if group else title
        target_dir = AUDIO_ROOT / group if group else AUDIO_ROOT
        mp3_path = target_dir / f"{title}.mp3"

        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        cached = old_items.get(key, {}).get("hash") == digest and mp3_path.is_file()

        if cached:
            print(f"  [cached] {key}.mp3")
            skipped.append(key)
        else:
            print(f"  [tts] {key} ({len(text)} 字符)")
            target_dir.mkdir(parents=True, exist_ok=True)
            try:
                asyncio.run(synth(text, mp3_path))
            except Exception as exc:
                print(f"    [error] 合成失败：{exc}")
                failed.append(src.name)
                if mp3_path.exists() and mp3_path.stat().st_size < 1024:
                    mp3_path.unlink(missing_ok=True)
                continue
            generated.append(key)
            print(f"    完成 {mp3_path.stat().st_size / 1024:.1f} KB")

        segments = [*AUDIO_SUBDIR.parts]
        if group:
            segments.extend(group.split("/"))
        segments.append(f"{title}.mp3")

        new_items[key] = {
            "group": group,
            "title": title,
            "source": src.relative_to(ROOT).as_posix(),
            "hash": digest,
            "chars": len(text),
            "size_kb": round(mp3_path.stat().st_size / 1024, 1) if mp3_path.is_file() else 0,
            "path": "/".join(segments),
            "url": to_url(segments),
            "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    # 清理源文件已删除的音频，避免仓库持续膨胀
    for key in list(old_items.keys()):
        if key in new_items:
            continue
        rel = old_items[key].get("path", "")
        if rel:
            stale = DOCS_DIR / rel
            if stale.is_file():
                print(f"  [clean] 源文件已删除，移除 {rel}")
                stale.unlink()
                parent = stale.parent
                while parent != DOCS_DIR and parent.is_dir() and not any(parent.iterdir()):
                    parent.rmdir()
                    parent = parent.parent

    manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "voice": VOICE,
        "rate": RATE,
        "total": len(new_items),
        "items": new_items,
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    build_index(new_items)

    total_mb = sum(f.stat().st_size for f in AUDIO_ROOT.rglob("*.mp3")) / (1024 * 1024)

    print("\n--- 汇总 ---")
    print(f"新生成 {len(generated)} | 未变动 {len(skipped)} | 失败 {len(failed)}")
    print(f"音频总量 {total_mb:.2f} MB（Pages 软上限约 1024 MB）")
    if PUBLIC_BASE:
        print(f"地址前缀 {PUBLIC_BASE}/{AUDIO_SUBDIR.as_posix()}/")
    if failed:
        print(f"失败清单：{', '.join(failed)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
