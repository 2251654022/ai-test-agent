"""FastAPI Web 应用 - 仪表盘和所有页面路由"""
import json
from datetime import datetime
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import database as db
import agents
import knowledge_base as kb
from seed_data import seed_database

app = FastAPI(title="智能客服质检Agent系统")

# 挂载静态文件和模板
import os
base_dir = os.path.dirname(__file__)
app.mount("/static", StaticFiles(directory=os.path.join(base_dir, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(base_dir, "templates"))

# ── 工具函数 ──
def json_loads_safe(s, default=None):
    try:
        return json.loads(s)
    except (json.JSONDecodeError, TypeError):
        return default if default is not None else []

def format_dt(ts: str) -> str:
    try:
        return datetime.fromisoformat(ts).strftime('%m-%d %H:%M')
    except Exception:
        return ts[:16] if ts else ""

# 注册模板过滤器
templates.env.filters['json_loads'] = json_loads_safe
templates.env.filters['format_dt'] = format_dt

# ──────────────────── 页面路由 ────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """总览仪表盘"""
    total_convs = db.count_conversations()
    flagged_convs = db.count_conversations(flagged=True)
    stats = db.get_quality_stats()
    gaps_open = db.count_knowledge_gaps(status='open')
    gaps_total = db.count_knowledge_gaps()
    patches_pending = db.count_knowledge_patches(status='pending_review')
    kb_count = db.count_knowledge_entries()
    reports = db.get_verification_reports(limit=5)
    recent_convs = db.get_conversations(limit=10)

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "total_convs": total_convs,
        "flagged_convs": flagged_convs,
        "avg_score": round(stats['avg_score'] or 0, 1),
        "low_score_count": stats['low_score_count'],
        "gaps_open": gaps_open,
        "gaps_total": gaps_total,
        "patches_pending": patches_pending,
        "kb_count": kb_count,
        "reports": reports,
        "recent_convs": recent_convs,
    })


@app.get("/conversations", response_class=HTMLResponse)
async def conversations_list(request: Request):
    """会话监控列表"""
    convs = db.get_conversations(limit=100)
    return templates.TemplateResponse("conversations.html", {
        "request": request,
        "conversations": convs,
    })


@app.get("/conversations/{conv_id}", response_class=HTMLResponse)
async def conversation_detail(request: Request, conv_id: int):
    """单条会话质检详情"""
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(404)
    report = db.get_quality_report(conv_id)
    return templates.TemplateResponse("detail.html", {
        "request": request,
        "conversation": conv,
        "report": report,
    })


@app.get("/gaps", response_class=HTMLResponse)
async def gaps_list(request: Request):
    """知识缺口列表"""
    gaps = db.get_knowledge_gaps()
    # 关联会话信息
    for gap in gaps:
        conv = db.get_conversation(gap['conversation_id'])
        gap['conversation'] = conv
        patches = db.get_knowledge_patches()
        gap['patches'] = [p for p in patches if p['gap_id'] == gap['id']]
    return templates.TemplateResponse("gaps.html", {
        "request": request,
        "gaps": gaps,
    })


@app.get("/review", response_class=HTMLResponse)
async def review_queue(request: Request):
    """知识补丁审核队列"""
    patches = db.get_knowledge_patches()
    for patch in patches:
        gaps = db.get_knowledge_gaps()
        gap = next((g for g in gaps if g['id'] == patch['gap_id']), None)
        patch['gap'] = gap
        if gap:
            conv = db.get_conversation(gap['conversation_id'])
            patch['conversation'] = conv
    return templates.TemplateResponse("review.html", {
        "request": request,
        "patches": patches,
    })


@app.get("/verification", response_class=HTMLResponse)
async def verification_reports(request: Request):
    """闭环验证报告"""
    reports = db.get_verification_reports(limit=20)
    return templates.TemplateResponse("verification.html", {
        "request": request,
        "reports": reports,
    })


@app.get("/knowledge", response_class=HTMLResponse)
async def knowledge_entries(request: Request):
    """知识库管理"""
    entries = kb.get_all_entries()
    return templates.TemplateResponse("knowledge.html", {
        "request": request,
        "entries": entries,
    })


# ──────────────────── API 路由 (操作) ────────────────────

@app.post("/api/run-monitor")
async def api_run_monitor():
    """对全部 pending 会话执行监听 Agent"""
    convs = db.get_conversations(status='pending')
    results = []
    for conv in convs:
        flagged, reasons = agents.monitor_conversation(conv)
        if flagged:
            db.update_conversation(conv['id'], {
                'flagged': True,
                'flag_reasons': json.dumps(reasons, ensure_ascii=False),
                'status': 'flagged'
            })
        else:
            db.update_conversation(conv['id'], {'status': 'analyzed'})
        results.append({'id': conv['id'], 'flagged': flagged, 'reasons': reasons})
    return JSONResponse({'processed': len(results), 'flagged': sum(1 for r in results if r['flagged'])})


@app.post("/api/run-analysis/{conv_id}")
async def api_run_analysis(conv_id: int):
    """对单条会话执行质检分析"""
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(404)
    quality = await agents.analyze_conversation(conv)
    db.insert_quality_report(quality)
    db.update_conversation(conv_id, {'status': 'analyzed'})

    # 如果低分，执行缺口检测
    gap_result = None
    patch_result = None
    if quality['total_score'] < agents.GAP_DETECTION['min_low_score']:
        gap_data = await agents.detect_knowledge_gap(quality, conv)
        if gap_data:
            gid = db.insert_knowledge_gap(gap_data)
            gap_data['id'] = gid
            gap_result = gap_data

            # 生成补丁
            patch_data = await agents.generate_knowledge_patch(gap_data, conv)
            pid = db.insert_knowledge_patch(patch_data)
            patch_data['id'] = pid
            patch_result = patch_data

    return JSONResponse({
        'quality': quality,
        'gap': gap_result,
        'patch': patch_result,
    })


@app.post("/api/run-pipeline")
async def api_run_pipeline():
    """对全部 pending 会话执行完整流程"""
    convs = db.get_conversations(status='pending')
    results = []
    for conv in convs:
        result = await agents.run_full_pipeline(conv['id'], conv)
        # 保存结果
        if result['quality']:
            db.insert_quality_report(result['quality'])
            db.update_conversation(conv['id'], {
                'status': 'analyzed',
                'flagged': result['monitor']['flagged'],
                'flag_reasons': json.dumps(result['monitor']['reasons'], ensure_ascii=False),
            })
        if result['gap']:
            gid = db.insert_knowledge_gap(result['gap'])
            result['gap']['id'] = gid
        if result['patch']:
            result['patch']['gap_id'] = result['gap']['id'] if result['gap'] else 1
            pid = db.insert_knowledge_patch(result['patch'])
            result['patch']['id'] = pid
        results.append(result)
    return JSONResponse({'processed': len(results)})


@app.post("/api/approve-patch/{patch_id}")
async def api_approve_patch(patch_id: int, reviewer: str = Form("admin"), comment: str = Form("")):
    """审核通过知识补丁，将其加入知识库"""
    patches = db.get_knowledge_patches()
    patch = next((p for p in patches if p['id'] == patch_id), None)
    if not patch:
        raise HTTPException(404)

    # 更新补丁状态
    db.update_knowledge_patch(patch_id, {
        'status': 'applied',
        'reviewer': reviewer,
        'review_comment': comment or '审核通过',
    })

    # 添加知识库条目
    kb.add_knowledge_entry(
        title=patch['title'],
        content=patch['content'],
        category=patch['category'],
        tags=json_loads_safe(patch['tags'], []),
    )

    # 更新缺口状态
    db.update_knowledge_gap(patch['gap_id'], {'status': 'resolved'})

    return JSONResponse({'status': 'ok'})


@app.post("/api/reject-patch/{patch_id}")
async def api_reject_patch(patch_id: int, reviewer: str = Form("admin"), comment: str = Form("内容需修改")):
    """驳回知识补丁"""
    db.update_knowledge_patch(patch_id, {
        'status': 'rejected',
        'reviewer': reviewer,
        'review_comment': comment,
    })
    return JSONResponse({'status': 'ok'})


@app.post("/api/run-verification")
async def api_run_verification():
    """手动触发周度验证"""
    from scheduler import weekly_verification_job
    await weekly_verification_job()
    return JSONResponse({'status': 'ok', 'message': '验证报告已生成'})


@app.post("/api/reset")
async def api_reset():
    """重置数据库并重新生成演示数据"""
    import os
    from config import DATABASE_PATH
    if os.path.exists(DATABASE_PATH):
        os.remove(DATABASE_PATH)
    seed_database()
    return JSONResponse({'status': 'ok', 'message': '数据库已重置'})


# ── 启动 ──
@app.on_event("startup")
async def startup():
    seed_database()
    from scheduler import start_scheduler
    start_scheduler()
