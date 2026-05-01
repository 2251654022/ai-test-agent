"""Flask Web 应用 - 仪表盘和所有页面路由"""
import json
import os
import asyncio
from datetime import datetime
from flask import Flask, request, render_template, redirect, url_for, jsonify
import database as db
import agents
import knowledge_base as kb

base_dir = os.path.dirname(__file__)
app = Flask(__name__, template_folder=os.path.join(base_dir, 'templates'),
            static_folder=os.path.join(base_dir, 'static'))

# ── 工具函数 ──
def json_loads_safe(s, default=None):
    try:
        return json.loads(s)
    except (json.JSONDecodeError, TypeError):
        return default if default is not None else []

def format_dt(ts):
    try:
        return datetime.fromisoformat(ts).strftime('%m-%d %H:%M')
    except Exception:
        return ts[:16] if ts else ""

app.jinja_env.filters['json_loads'] = json_loads_safe
app.jinja_env.filters['format_dt'] = format_dt

# ── 同步调用 async agent 的辅助函数 ──
def run_async(coro):
    """在同步代码中运行 async 函数"""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 在已运行的事件循环中，创建新的事件循环
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, coro)
                return future.result()
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)

# ──────────────────── 页面路由 ────────────────────

@app.route("/")
def dashboard():
    total_convs = db.count_conversations()
    flagged_convs = db.count_conversations(flagged=True)
    stats = db.get_quality_stats()
    gaps_open = db.count_knowledge_gaps(status='open')
    gaps_total = db.count_knowledge_gaps()
    patches_pending = db.count_knowledge_patches(status='pending_review')
    kb_count = db.count_knowledge_entries()
    reports = db.get_verification_reports(limit=5)
    recent_convs = db.get_conversations(limit=10)
    return render_template("dashboard.html",
        total_convs=total_convs, flagged_convs=flagged_convs,
        avg_score=round(stats['avg_score'] or 0, 1),
        low_score_count=stats['low_score_count'],
        gaps_open=gaps_open, gaps_total=gaps_total,
        patches_pending=patches_pending, kb_count=kb_count,
        reports=reports, recent_convs=recent_convs)

@app.route("/conversations")
def conversations_list():
    convs = db.get_conversations(limit=100)
    return render_template("conversations.html", conversations=convs)

@app.route("/conversations/<int:conv_id>")
def conversation_detail(conv_id):
    conv = db.get_conversation(conv_id)
    if not conv:
        return "Not Found", 404
    report = db.get_quality_report(conv_id)
    return render_template("detail.html", conversation=conv, report=report)

@app.route("/gaps")
def gaps_list():
    gaps = db.get_knowledge_gaps()
    for gap in gaps:
        conv = db.get_conversation(gap['conversation_id'])
        gap['conversation'] = conv
        patches = db.get_knowledge_patches()
        gap['patches'] = [p for p in patches if p['gap_id'] == gap['id']]
    return render_template("gaps.html", gaps=gaps)

@app.route("/review")
def review_queue():
    patches = db.get_knowledge_patches()
    for patch in patches:
        gaps = db.get_knowledge_gaps()
        gap = next((g for g in gaps if g['id'] == patch['gap_id']), None)
        patch['gap'] = gap
        if gap:
            conv = db.get_conversation(gap['conversation_id'])
            patch['conversation'] = conv
    return render_template("review.html", patches=patches)

@app.route("/knowledge")
def knowledge_entries():
    entries = kb.get_all_entries()
    return render_template("knowledge.html", entries=entries)

@app.route("/verification")
def verification_reports():
    reports = db.get_verification_reports(limit=20)
    return render_template("verification.html", reports=reports)

# ──────────────────── API 路由 ────────────────────

@app.route("/api/run-monitor", methods=["POST"])
def api_run_monitor():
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
    return jsonify({'processed': len(results), 'flagged': sum(1 for r in results if r['flagged'])})

@app.route("/api/run-analysis/<int:conv_id>", methods=["POST"])
def api_run_analysis(conv_id):
    conv = db.get_conversation(conv_id)
    if not conv:
        return jsonify({'error': 'not found'}), 404
    quality = run_async(agents.analyze_conversation(conv))
    db.insert_quality_report(quality)
    db.update_conversation(conv_id, {'status': 'analyzed'})

    gap_result = None
    patch_result = None
    if quality['total_score'] < agents.GAP_DETECTION['min_low_score']:
        gap_data = run_async(agents.detect_knowledge_gap(quality, conv))
        if gap_data:
            gid = db.insert_knowledge_gap(gap_data)
            gap_data['id'] = gid
            gap_result = gap_data
            patch_data = run_async(agents.generate_knowledge_patch(gap_data, conv))
            pid = db.insert_knowledge_patch(patch_data)
            patch_data['id'] = pid
            patch_result = patch_data

    return jsonify({'quality': quality, 'gap': gap_result, 'patch': patch_result})

@app.route("/api/run-pipeline", methods=["POST"])
def api_run_pipeline():
    convs = db.get_conversations(status='pending')
    results = []
    for conv in convs:
        result = run_async(agents.run_full_pipeline(conv['id'], conv))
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
    return jsonify({'processed': len(results)})

@app.route("/api/approve-patch/<int:patch_id>", methods=["POST"])
def api_approve_patch(patch_id):
    patches = db.get_knowledge_patches()
    patch = next((p for p in patches if p['id'] == patch_id), None)
    if not patch:
        return jsonify({'error': 'not found'}), 404

    reviewer = request.form.get('reviewer', 'admin')
    comment = request.form.get('comment', '审核通过')
    db.update_knowledge_patch(patch_id, {
        'status': 'applied', 'reviewer': reviewer, 'review_comment': comment,
    })
    kb.add_knowledge_entry(
        title=patch['title'], content=patch['content'],
        category=patch['category'], tags=json_loads_safe(patch['tags'], []),
    )
    db.update_knowledge_gap(patch['gap_id'], {'status': 'resolved'})
    return jsonify({'status': 'ok'})

@app.route("/api/reject-patch/<int:patch_id>", methods=["POST"])
def api_reject_patch(patch_id):
    reviewer = request.form.get('reviewer', 'admin')
    comment = request.form.get('comment', '内容需修改')
    db.update_knowledge_patch(patch_id, {
        'status': 'rejected', 'reviewer': reviewer, 'review_comment': comment,
    })
    return jsonify({'status': 'ok'})

@app.route("/api/run-verification", methods=["POST"])
def api_run_verification():
    from scheduler import run_verification_job_sync
    run_verification_job_sync()
    return jsonify({'status': 'ok', 'message': '验证报告已生成'})

@app.route("/api/reset", methods=["POST"])
def api_reset():
    from config import DATABASE_PATH
    if os.path.exists(DATABASE_PATH):
        os.remove(DATABASE_PATH)
    from seed_data import seed_database
    seed_database()
    return jsonify({'status': 'ok', 'message': '数据库已重置'})
