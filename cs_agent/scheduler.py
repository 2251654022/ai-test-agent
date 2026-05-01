"""APScheduler 定时任务 - 周度闭环验证"""
import asyncio
from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from config import SCHEDULER_CONFIG
import database as db

scheduler = BackgroundScheduler()


def run_verification_job_sync():
    """同步包装，供 Flask 路由和定时任务调用"""
    from agents import run_verification

    now = datetime.now()
    week_ago = now - timedelta(days=7)

    all_convs = db.get_conversations(limit=1000)
    week_convs = [c for c in all_convs if c['start_time'] >= week_ago.isoformat()]

    conv_ids = [c['id'] for c in week_convs]
    reports = []
    for cid in conv_ids:
        r = db.get_quality_report(cid)
        if r:
            reports.append(r)

    gaps = db.get_knowledge_gaps()
    patches = db.get_knowledge_patches()
    entries_before = db.count_knowledge_entries()

    if not week_convs:
        print(f"[{now}] 本周无会话数据，跳过验证。")
        return

    report = asyncio.run(run_verification(
        db_conversations=week_convs,
        quality_reports=reports,
        gaps=gaps,
        patches=patches,
        entries_before=entries_before - len([p for p in patches if p['status'] == 'applied']),
        entries_after=entries_before,
    ))
    db.insert_verification_report(report)
    print(f"[{now}] 周度验证完成。会话: {report['total_conversations']}, 均分: {report['avg_score_after']}")


def start_scheduler():
    day_map = {
        'monday': 'mon', 'tuesday': 'tue', 'wednesday': 'wed',
        'thursday': 'thu', 'friday': 'fri', 'saturday': 'sat', 'sunday': 'sun',
    }
    day = day_map.get(SCHEDULER_CONFIG['verification_day'], 'mon')
    hour = SCHEDULER_CONFIG['verification_hour']

    scheduler.add_job(
        run_verification_job_sync,
        'cron',
        day_of_week=day,
        hour=hour,
        minute=0,
        id='weekly_verification',
        replace_existing=True,
    )
    scheduler.start()
    print(f"调度器已启动：每周{day} {hour}:00 执行验证任务")
