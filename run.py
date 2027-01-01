#!/usr/bin/env python3
"""Run once. A scheduler (GitHub Actions/systemd) invokes this script daily."""
from __future__ import annotations
import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import yaml
from radar import collect, reading
from radar.archive import Archive, archive_lock
from radar.core import READING_TYPES, Store, load_json, now_iso
from radar.page import publish
from radar.trends import build_trends
from radar.insights import build_insights

ROOT = Path(__file__).resolve().parent

def build_site(store: Store, cfg: dict, state: dict, preview: bool = False) -> Path:
    papers = []
    sections = {kind: [] for kind in sorted(READING_TYPES)}
    for p in store.papers.values():
        if p.get("document_type") in sections:
            sections[p["document_type"]].append(p)
            continue
        if p.get("score", 0) < cfg["site"]["minimum_score"]:
            continue
        if cfg["site"].get("hide_nonresearch", True) and p.get("document_type") == "commentary":
            continue
        papers.append(p)
    # Keep ordering explicit: record change is discovery time, not publication time.
    papers.sort(key=lambda p: (p.get("record_changed_at", ""), p.get("score", 0)), reverse=True)
    limit = cfg["site"].get("max_display", 12000)
    visible = papers[:limit]
    truncated = len(papers) > limit
    # Keep the existing paper quota independent of the two curated collections.
    for section in sections.values():
        section.sort(key=lambda p: p.get("published_at") or p.get("source_updated_at") or "", reverse=True)
        cap = cfg["site"].get("max_per_reading_section", 500)
        visible.extend(section[:cap])
        truncated |= len(section) > cap
    # Keep older editions' checkpoints in the archive, but don't count an
    # inactive source as a success or failure of the latest run after rollover.
    sources = state.get("sources", {})
    last_run = state.get("last_run", {})
    if "source_names" in last_run:
        sources = {name: sources[name] for name in last_run["source_names"] if name in sources}
    payload = {
        "meta": {"title": cfg["site"]["title"], "subtitle": cfg["site"]["subtitle"],
                 "timezone": cfg["site"]["timezone"], "generated_at": now_iso(),
                 "mode": "preview" if preview else "live", "displayed": len(visible),
                 "total_in_store": len(store.papers), "display_truncated": truncated,
                 "last_run": last_run, "sources": sources},
        "topics": [{"id": t["id"], "label": t["label"]} for t in cfg["topics"]],
        "papers": [{k: v for k, v in p.items() if k not in {"records", "aliases"}} for p in visible]
    }
    last = payload["meta"]["last_run"]
    stamp = last.get("checked_at" if preview else "finished_at") or payload["meta"]["generated_at"]
    as_of = datetime.fromisoformat(stamp).date()
    payload["trends"] = build_trends(payload["papers"], as_of)
    payload["insights"] = build_insights(payload["papers"], as_of)
    return publish(ROOT, payload, store.papers, math_history=papers[limit:] if not preview else ())


def build_jobs(cfg: dict, http: collect.HTTP, state: dict):
    year = datetime.now(timezone.utc).year
    jobs = []
    def since(name: str) -> str:
        prior = state.get("sources", {}).get(name, {}).get("last_success_at")
        if prior:
            return (datetime.fromisoformat(prior) - timedelta(days=cfg["fetch"]["overlap_days"])).isoformat(timespec="seconds")
        return (datetime.now(timezone.utc) - timedelta(days=cfg["fetch"]["bootstrap_days"])).isoformat(timespec="seconds")
    sources = cfg["sources"]
    for kind, label in reading.SECTIONS.items():
        for spec in sources.get(kind + "s", []):
            if spec.get("enabled", True):
                jobs.append((f"{label} · {spec['name']}", lambda k=kind, s=spec: reading.collect(http, k, s)))
    if sources["arxiv"].get("enabled"):
        def arxiv_job(retry_budget=None):
            old = state.get("sources", {}).get("arXiv", {})
            resume = old.get("attempted_at", "") if old.get("status") in {"partial", "error"} else ""
            return collect.arxiv(http, cfg, since("arXiv"), cursor=state.get("cursors", {}).get("arXiv"),
                                 resume_after=resume, retry_budget=retry_budget)
        jobs.append(("arXiv", arxiv_job))
    for journal in sources.get("journals", []):
        if journal.get("enabled", True):
            jobs.append((journal["name"], lambda j=journal: collect.journal(http, cfg, j, since(j["name"]))))
    spec = sources["openreview"]
    if spec.get("enabled"):
        for offset in spec["year_offsets"]:
            for template in spec["venue_templates"]:
                venue = template.format(year=year + offset)
                jobs.append((venue, lambda v=venue: collect.openreview(
                    http, cfg, v, cursor=state.get("cursors", {}).get(v))))
    if sources["pmlr"].get("enabled"):
        jobs.append(("PMLR", lambda: collect.pmlr(http, cfg, state)))
    spec = sources["acl"]
    if spec.get("enabled"):
        for offset in spec["year_offsets"]:
            for conference in spec["collections"]:
                collection = f"{year + offset}.{conference}"
                jobs.append((collection, lambda c=collection: collect.acl(http, cfg, c)))
    spec = sources["cvf"]
    if spec.get("enabled"):
        for offset in spec["year_offsets"]:
            for conference in spec["conferences"]:
                if conference == "ICCV" and (year + offset) % 2 == 0:
                    continue
                collection = f"{conference}{year + offset}"
                jobs.append((collection, lambda c=collection: collect.cvf(http, cfg, c, state)))
    return jobs

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--migrate-archive", action="store_true", help="离线迁移旧归档并核验全库与状态")
    mode.add_argument("--export-v1", type=Path, metavar="DIR", help="向新目录导出完整旧格式归档及对应状态")
    mode.add_argument("--preview", action="store_true", help="使用可溯源的少量人工样例生成离线预览，不联网、不写实时库")
    mode.add_argument("--build-only", action="store_true", help="只用已保存的库重建页面，不更新抓取时间")
    parser.add_argument("--source", action="append", default=[], help="仅运行名称包含该文本的来源，可重复")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    overrides = yaml.safe_load((ROOT / "overrides.yaml").read_text(encoding="utf-8")) or []
    if args.preview:
        store = Store({"papers": []}, cfg)
        fixture = load_json(ROOT / "data/preview.json", {"records": []})
        store.ingest(fixture["records"], fixture["checked_at"])
        store.apply_overrides(overrides)
        state = {"sources": {name: {"status": "untested", "note": "已实现适配器；当前环境未完成在线端到端测试。"}
                             for name, _ in build_jobs(cfg, collect.HTTP(cfg), {})},
                 "last_run": {"mode": "preview", "checked_at": fixture["checked_at"]}}
        print("Preview:", build_site(store, cfg, state, preview=True))
        return 0
    data = ROOT / "data"
    with archive_lock(data):
        archive = Archive(data)
        payload, state = archive.read()
        store = Store(payload, cfg)
        if args.migrate_archive:
            if not archive.manifest:
                state_bytes = (data / "state.json").read_bytes()
                archive.checkpoint(store, state, full=True, state_bytes=state_bytes)
                restored, _ = archive.read()
                if restored != store.payload() or (data / "state.json").read_bytes() != state_bytes:
                    raise ValueError("Migration verification failed")
            print(f"Verified sharded archive: {len(store.papers)} papers, {len(store.index)} aliases")
            return 0
        if args.export_v1:
            args.export_v1.mkdir(parents=True, exist_ok=False)
            save_json(args.export_v1 / "store.json", store.payload())
            (args.export_v1 / "state.json").write_bytes((data / "state.json").read_bytes())
            return 0
        return run_live(args, archive, store, state, cfg, overrides)


def run_live(args, archive, store, state, cfg, overrides):
    if args.build_only:
        for p in store.papers.values():
            store.summarize(p)
        store.apply_overrides(overrides)
        print("Built from stored data:", build_site(store, cfg, state))
        return 0
    http = collect.HTTP(cfg)
    state.setdefault("sources", {})
    started = now_iso()
    added = changed = 0
    attempted = []
    failed = set()
    # Use time spent on independent sources as cooldown, never a busy retry loop.
    # A late, single recovery pass shares the original request budget.
    deadline = time.monotonic() + 30 * 60
    jobs = [(name, job, None) for name, job in build_jobs(cfg, http, state)]
    for name, job, retry in jobs:
        if args.source and not any(s.casefold() in name.casefold() for s in args.source):
            continue
        if retry:
            if time.time() < retry.retry_at or time.monotonic() >= deadline:
                continue
            print("[arXiv] 其他来源采集完毕，补查未完成批次。", flush=True)
        else:
            attempted.append(name)
        old = state["sources"].get(name, {})
        attempted_at = now_iso()
        print(f"[{name}] collecting...", flush=True)
        try:
            result = job(retry_budget=retry.remaining) if retry else job()
            new_count, change_count = store.ingest(result.records, attempted_at)
            # Advance pagination only after ingest, in the same checkpoint as the records.
            if result.cursor:
                state.setdefault("cursors", {})[name] = result.cursor
            elif not result.failed:
                state.get("cursors", {}).pop(name, None)
            added += new_count
            changed += change_count
            if result.failed:
                failed.add(name)
                if name == "arXiv" and not retry and result.retry_at and result.remaining:
                    jobs.append((name, job, result))
            elif result.complete:
                failed.discard(name)
            status = "ok" if result.complete else "partial"
            if result.failed and not result.records:
                status = "error"
            if not result.available:
                status = "unavailable"
            report = dict(status=status, attempted_at=attempted_at,
                          last_success_at=(result.watermark or attempted_at) if result.complete and result.available and not result.failed else old.get("last_success_at", ""),
                          fetched=len(result.records), added=new_count, changed=change_count, note=collect.public_note(result.note))
        except Exception as exc:
            failed.add(name)
            report = dict(status="error", attempted_at=attempted_at, last_success_at=old.get("last_success_at", ""),
                          fetched=0, added=0, changed=0, note=collect.public_note(f"{type(exc).__name__}: {exc}"))
        if retry:
            report["attempted_at"] = old["attempted_at"]
            report["added"] += old["added"]
            report["changed"] += old["changed"]
            report["fetched"] += old["fetched"]
            if report["fetched"] and report["status"] == "error":
                report["status"] = "partial"
            report["note"] = collect.public_note(
                f"冷却后补查：{report['note']} 首次尝试：{old['note'][:400]} 两次读取数可能重叠。")
        state["sources"][name] = report
        print(f"[{name}] {report['status']}: {report['fetched']} metadata records. {report['note']}", flush=True)
        # Checkpoints allow a later run to recover progress after interruption.
        archive.checkpoint(store, state)
    if not attempted:
        print("No sources selected.", file=sys.stderr)
        return 2
    # Re-score old entries too, so changing config takes effect without a re-download.
    for p in store.papers.values():
        store.summarize(p)
    store.apply_overrides(overrides)
    errors = len(failed)
    state["last_run"] = {"started_at": started, "finished_at": now_iso(), "attempted_sources": len(attempted),
                         "source_names": attempted,
                         "failed_sources": errors, "added": added, "changed": changed}
    archive.checkpoint(store, state, full=True)
    # Report only unresolved failures, after any deferred recovery has finished.
    for name in sorted(failed):
        message = f"{name} — {state['sources'][name]['note']}"
        if __name__ == "__main__" and os.getenv("GITHUB_ACTIONS") == "true":
            message = "::error::" + message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(message, file=sys.stderr)
    print("Site:", build_site(store, cfg, state))
    return 1 if errors else 0

if __name__ == "__main__":
    raise SystemExit(main())
