"""APScheduler 定时任务 - 周度闭环验证"""
from datetime import datetime, timedelta
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from config import SCHEDULER_CONFIG
import database as db

scheduler = AsyncIOScheduler()


async def weekly_verification_job():
    """每周验证任务：统计本周数据，生成验证报告"""
    from agents import run_verification

    now = datetime.now()
    week_ago = now - timedelta(days=7)

    # 获取本周数据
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

    # 执行验证
    if week_convs:
        report = await run_verification(
            db_conversations=week_convs,
            quality_reports=reports,
            gaps=gaps,
            patches=patches,
            entries_before=entries_before - len([p for p in patches if p['status'] == 'applied']),
            entries_after=entries_before,
        )
        db.insert_verification_report(report)
        print(f"[{now}] 周度验证完成。总会话: {report['total_conversations']}, 平均分: {report['avg_score_after']}")


def start_scheduler():
    """启动定时任务调度器"""
    day_map = {
        'monday': 'mon', 'tuesday': 'tue', 'wednesday': 'wed',
        'thursday': 'thu', 'friday': 'fri', 'saturday': 'sat', 'sunday': 'sun',
    }
    day = day_map.get(SCHEDULER_CONFIG['verification_day'], 'mon')
    hour = SCHEDULER_CONFIG['verification_hour']

    scheduler.add_job(
        weekly_verification_job,
        'cron',
        day_of_week=day,
        hour=hour,
        minute=0,
        id='weekly_verification',
        replace_existing=True,
    )
    scheduler.start()
    print(f"调度器已启动：每周{day} {hour}:00 执行验证任务")
