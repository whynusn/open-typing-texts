from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from .timeutil import utc_iso_from_ts

INLINE_CONTENT_CHAR_LIMIT = 4096
DEFAULT_SEGMENT_SIZE = 1000
IDENTIFIER_RE = re.compile(r"^[a-zA-Z0-9_]+$")


def sha256_text(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def valid_identifier(value: str) -> bool:
    return bool(value) and bool(IDENTIFIER_RE.match(value))


def entries_from_content_file(path: Path, include_content: bool = True) -> list[dict]:
    """Return normalized OTT entries from one legacy content file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(data, dict):
        return []
    source_key = str(data.get("source_key") or path.stem)
    source_label = str(data.get("title") or source_key)
    raw_top_meta = data.get("metadata")
    top_meta: dict = raw_top_meta if isinstance(raw_top_meta, dict) else {}
    raw_entries = _raw_entries(data, top_meta, path)
    base_ids: list[str] = []
    for entry in raw_entries:
        content = (
            entry.get("content", "") if isinstance(entry.get("content"), str) else ""
        )
        base_ids.append(_entry_base_id(source_key, entry, content))
    duplicate_bases = {value for value in base_ids if base_ids.count(value) > 1}

    result = []
    for entry, base_id in zip(raw_entries, base_ids, strict=False):
        content = (
            entry.get("content", "") if isinstance(entry.get("content"), str) else ""
        )
        if not content:
            continue
        raw_meta = entry.get("metadata")
        meta: dict = raw_meta if isinstance(raw_meta, dict) else {}
        content_hash = sha256_text(content)
        entry_id = str(entry.get("entry_id") or meta.get("entry_id") or "")
        if not valid_identifier(entry_id):
            entry_id = base_id
            if base_id in duplicate_bases:
                entry_id = f"{base_id}_{content_hash.removeprefix('sha256:')[:8]}"
        revision_id = str(entry.get("revision_id") or meta.get("revision_id") or "")
        if not valid_identifier(revision_id):
            revision_id = (
                "rev_"
                + hashlib.sha256(
                    f"{entry_id}\0{content_hash}".encode("utf-8")
                ).hexdigest()[:24]
            )
        char_count = len(content)
        content_mode = (
            "inline" if char_count <= INLINE_CONTENT_CHAR_LIMIT else "segmented"
        )
        normalized = {
            "entry_id": entry_id,
            "source_key": source_key,
            "source_label": source_label,
            "title": str(entry.get("title") or source_label or source_key),
            "preview": content[:100].replace("\n", " ").strip(),
            "category": str(meta.get("category", top_meta.get("category", "")) or ""),
            "tags": meta.get("tags", [])
            if isinstance(meta.get("tags", []), list)
            else [],
            "fetched_at": str(entry.get("fetched_at", "") or ""),
            "char_count": char_count,
            "charCount": char_count,
            "content_mode": content_mode,
            "current_revision_id": revision_id,
            "revision_id": revision_id,
            "content_hash": content_hash,
            "segment_count": (
                (char_count + DEFAULT_SEGMENT_SIZE - 1) // DEFAULT_SEGMENT_SIZE
                if content_mode == "segmented"
                else 0
            ),
            "segment_size_hint": (
                DEFAULT_SEGMENT_SIZE if content_mode == "segmented" else 0
            ),
        }
        if include_content:
            normalized["content"] = content
        result.append(normalized)
    return result


def entry_summary(entry: dict) -> dict:
    return {
        "entry_id": entry["entry_id"],
        "source_key": entry["source_key"],
        "title": entry.get("title", ""),
        "preview": entry.get("preview", ""),
        "char_count": entry.get("char_count", 0),
        "charCount": entry.get("char_count", 0),
        "content_mode": entry.get("content_mode", "inline"),
        "current_revision_id": entry.get("current_revision_id", ""),
        "updated_at": entry.get("fetched_at", ""),
        "fetched_at": entry.get("fetched_at", ""),
        "category": entry.get("category", ""),
        "tags": entry.get("tags", []),
        "source_label": entry.get("source_label", ""),
        "segment_count": entry.get("segment_count", 0),
        "segment_size_hint": entry.get("segment_size_hint", 0),
    }


def entry_detail(entry: dict, include_content: bool = True) -> dict:
    detail = entry_summary(entry)
    detail.update(
        {
            "content_hash": entry.get("content_hash", ""),
            "revision_id": entry.get("current_revision_id", ""),
        }
    )
    if entry.get("content_mode") == "segmented":
        detail["segment_count"] = entry.get("segment_count", 0)
        detail["segment_size_hint"] = entry.get(
            "segment_size_hint", DEFAULT_SEGMENT_SIZE
        )
        return detail
    detail["content"] = entry.get("content", "") if include_content else ""
    return detail


def build_static_profile(
    data_dir: Path, index: dict, adapter_version: str = ""
) -> None:
    """Generate the OTT Static Profile files beside registry_index.json."""
    all_entries = _entries_from_content_dir(data_dir)
    summaries = [entry_summary(entry) for entry in all_entries]
    sources = []
    for source in index.get("sources", []):
        if not isinstance(source, dict) or not source.get("source_key"):
            continue
        sources.append(
            {
                "source_key": str(source.get("source_key", "")),
                "label": str(source.get("label") or source.get("source_key") or ""),
                "description": str(source.get("description", "") or ""),
                "tags": [str(source.get("category", ""))]
                if source.get("category")
                else [],
                "rights_summary": "user-provided",
                "category": str(source.get("category", "") or ""),
                "entry_count": int(source.get("entries_count", 0) or 0),
                "char_count": int(source.get("charCount", 0) or 0),
                "updated_at": str(index.get("updated_at", "") or ""),
            }
        )

    _write_json(
        data_dir / "ott.json",
        {
            "protocol": "ott",
            "version": "1.0",
            "profiles": ["static"],
            "adapter_version": adapter_version,
            "updated_at": str(index.get("updated_at", "") or ""),
            "features": {
                "entry_summary": True,
                "inline_content": True,
                "segmented_content": True,
                "search": False,
                "static_fallback": True,
            },
        },
    )
    _write_json(data_dir / "sources.json", {"sources": sources, "total": len(sources)})
    _write_json(
        data_dir / "entries.json",
        {
            "entries": summaries,
            "total": len(summaries),
            "updated_at": index.get("updated_at", ""),
        },
    )

    entries_dir = data_dir / "entries"
    segments_dir = data_dir / "segments"

    # 增量同步：只写变化的文件、只删消失的文件，未变文件保持原样
    # （保留 mtime，下游静态托管/CDN 可按时间戳缓存，本地重建也更快）。
    desired_entries: dict[str, bytes] = {}
    for entry in all_entries:
        desired_entries[f"{entry['entry_id']}.json"] = json.dumps(
            entry_detail(entry), ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    _sync_generated_dir(entries_dir, desired_entries)

    desired_segments: dict[str, bytes] = {}
    for entry in all_entries:
        if entry.get("content_mode") == "segmented":
            for rel, text in _segment_payloads(entry).items():
                desired_segments[rel] = text.encode("utf-8")
    _sync_generated_dir(segments_dir, desired_segments)


def _raw_entries(data: dict, top_meta: dict, path: Path) -> list[dict]:
    entries = data.get("entries", [])
    if isinstance(entries, list) and entries:
        return [entry for entry in entries if isinstance(entry, dict)]
    content = data.get("content")
    if isinstance(content, str) and content:
        return [
            {
                "title": data.get("title", ""),
                "content": content,
                "metadata": top_meta,
                "fetched_at": utc_iso_from_ts(path.stat().st_mtime),
            }
        ]
    return []


def _entry_base_id(source_key: str, entry: dict, content: str) -> str:
    explicit = str(entry.get("entry_id") or "")
    raw_meta = entry.get("metadata")
    meta: dict = raw_meta if isinstance(raw_meta, dict) else {}
    explicit = explicit or str(meta.get("entry_id") or "")
    if valid_identifier(explicit):
        return explicit
    title = str(entry.get("title") or "").strip()
    identity = (
        f"{source_key}\0{title}" if title else f"{source_key}\0{sha256_text(content)}"
    )
    return "ent_" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]


def _entries_from_content_dir(data_dir: Path) -> list[dict]:
    content_dir = data_dir / "content"
    entries: list[dict] = []
    if content_dir.exists():
        for path in sorted(content_dir.glob("*.json")):
            entries.extend(entries_from_content_file(path, include_content=True))
    entries.sort(key=lambda item: item.get("fetched_at", "") or "", reverse=True)
    return entries


def _sync_generated_dir(dir_path: Path, desired: dict[str, bytes]) -> None:
    """把生成目录增量同步到 desired 状态（键为相对路径，值为文件字节）。

    内容未变的文件不重写（保留 mtime）；多余文件删除；空子目录清理。
    写入走临时文件 + replace，保持原子性。
    """
    dir_path.mkdir(parents=True, exist_ok=True)
    existing = {
        p.relative_to(dir_path).as_posix(): p
        for p in dir_path.rglob("*")
        if p.is_file()
    }
    for rel, path in existing.items():
        if rel not in desired:
            path.unlink()
    subdirs = sorted(
        (p for p in dir_path.rglob("*") if p.is_dir()),
        key=lambda p: len(p.parts),
        reverse=True,
    )
    for sub in subdirs:
        try:
            sub.rmdir()
        except OSError:
            pass
    for rel, payload in desired.items():
        target = dir_path / rel
        if target.exists() and target.read_bytes() == payload:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target.with_suffix(f"{target.suffix}.tmp")
        tmp_path.write_bytes(payload)
        tmp_path.replace(target)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    if path.exists() and path.read_bytes() == payload:
        return
    tmp_path = path.with_suffix(f"{path.suffix}.tmp")
    tmp_path.write_bytes(payload)
    tmp_path.replace(path)


def _segment_payloads(entry: dict) -> dict[str, str]:
    """计算一个 segmented 条目的分段文件集合：{相对路径: 文本}。"""
    content = str(entry.get("content", "") or "")
    revision_id = str(entry.get("current_revision_id", "") or "")
    segment_size = int(
        entry.get("segment_size_hint", DEFAULT_SEGMENT_SIZE) or DEFAULT_SEGMENT_SIZE
    )
    total = int(entry.get("segment_count", 0) or 0)
    payloads: dict[str, str] = {}
    for index in range(1, total + 1):
        start = (index - 1) * segment_size
        end = min(len(content), start + segment_size)
        payloads[f"{revision_id}/{index}.txt"] = content[start:end]
    return payloads
