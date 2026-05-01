"""SQLite 数据库操作层"""
import sqlite3
import os
from datetime import datetime
from config import DATABASE_PATH

def get_db():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    """初始化数据库表"""
    conn = get_db()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id TEXT NOT NULL,
        agent_name TEXT NOT NULL,
        channel TEXT DEFAULT 'online',
        messages TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT,
        duration_seconds INTEGER DEFAULT 0,
        resolved INTEGER DEFAULT 0,
        flagged INTEGER DEFAULT 0,
        flag_reasons TEXT DEFAULT '',
        status TEXT DEFAULT 'pending'
    );

    CREATE TABLE IF NOT EXISTS quality_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER UNIQUE NOT NULL,
        total_score REAL NOT NULL,
        attitude_score REAL NOT NULL,
        professionalism_score REAL NOT NULL,
        compliance_score REAL NOT NULL,
        efficiency_score REAL NOT NULL,
        analysis_detail TEXT NOT NULL,
        suggestions TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (conversation_id) REFERENCES conversations(id)
    );

    CREATE TABLE IF NOT EXISTS knowledge_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        category TEXT DEFAULT 'FAQ',
        tags TEXT DEFAULT '[]',
        source_conversation_id INTEGER,
        version INTEGER DEFAULT 1,
        active INTEGER DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS knowledge_gaps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NOT NULL,
        question TEXT NOT NULL,
        current_kb_match TEXT DEFAULT '',
        match_score REAL DEFAULT 0.0,
        severity TEXT DEFAULT 'medium',
        status TEXT DEFAULT 'open',
        detected_at TEXT NOT NULL,
        FOREIGN KEY (conversation_id) REFERENCES conversations(id)
    );

    CREATE TABLE IF NOT EXISTS knowledge_patches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gap_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        category TEXT DEFAULT 'FAQ',
        tags TEXT DEFAULT '[]',
        status TEXT DEFAULT 'pending_review',
        reviewer TEXT DEFAULT '',
        review_comment TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY (gap_id) REFERENCES knowledge_gaps(id)
    );

    CREATE TABLE IF NOT EXISTS verification_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        total_conversations INTEGER DEFAULT 0,
        avg_score_before REAL DEFAULT 0,
        avg_score_after REAL DEFAULT 0,
        resolution_rate_before REAL DEFAULT 0,
        resolution_rate_after REAL DEFAULT 0,
        gaps_found INTEGER DEFAULT 0,
        gaps_resolved INTEGER DEFAULT 0,
        knowledge_entries_added INTEGER DEFAULT 0,
        satisfaction_change REAL DEFAULT 0,
        summary TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)
    conn.commit()
    conn.close()

# ── Conversation CRUD ──
def insert_conversation(data: dict) -> int:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO conversations (customer_id, agent_name, channel, messages, start_time, end_time,
                                   duration_seconds, resolved, flagged, flag_reasons, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data['customer_id'], data['agent_name'], data.get('channel', 'online'),
          data['messages'], data['start_time'], data.get('end_time'),
          data.get('duration_seconds', 0), int(data.get('resolved', False)),
          int(data.get('flagged', False)), data.get('flag_reasons', ''),
          data.get('status', 'pending')))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def get_conversations(limit=50, offset=0, status=None, flagged=None):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT * FROM conversations WHERE 1=1"
    params = []
    if status:
        q += " AND status=?"; params.append(status)
    if flagged is not None:
        q += " AND flagged=?"; params.append(int(flagged))
    q += " ORDER BY start_time DESC LIMIT ? OFFSET ?"
    params += [limit, offset]
    cur.execute(q, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def get_conversation(conv_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM conversations WHERE id=?", (conv_id,))
    r = cur.fetchone()
    conn.close()
    return dict(r) if r else None

def count_conversations(status=None, flagged=None):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT COUNT(*) FROM conversations WHERE 1=1"
    params = []
    if status: q += " AND status=?"; params.append(status)
    if flagged is not None: q += " AND flagged=?"; params.append(int(flagged))
    cur.execute(q, params)
    c = cur.fetchone()[0]
    conn.close()
    return c

def update_conversation(conv_id: int, data: dict):
    conn = get_db()
    cur = conn.cursor()
    sets = ", ".join(f"{k}=?" for k in data)
    vals = list(data.values()) + [conv_id]
    cur.execute(f"UPDATE conversations SET {sets} WHERE id=?", vals)
    conn.commit()
    conn.close()

# ── Quality Report CRUD ──
def insert_quality_report(data: dict) -> int:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO quality_reports
        (conversation_id, total_score, attitude_score, professionalism_score,
         compliance_score, efficiency_score, analysis_detail, suggestions, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data['conversation_id'], data['total_score'], data['attitude_score'],
          data['professionalism_score'], data['compliance_score'], data['efficiency_score'],
          data['analysis_detail'], data['suggestions'], data['created_at']))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def get_quality_report(conv_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM quality_reports WHERE conversation_id=?", (conv_id,))
    r = cur.fetchone()
    conn.close()
    return dict(r) if r else None

def get_quality_stats():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as total, AVG(total_score) as avg_score FROM quality_reports")
    r = dict(cur.fetchone())
    cur.execute("SELECT COUNT(*) FROM quality_reports WHERE total_score < 6.0")
    r['low_score_count'] = cur.fetchone()[0]
    conn.close()
    return r

# ── Knowledge Entry CRUD ──
def insert_knowledge_entry(data: dict) -> int:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO knowledge_entries (title, content, category, tags, source_conversation_id,
                                        version, active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data['title'], data['content'], data.get('category', 'FAQ'),
          data.get('tags', '[]'), data.get('source_conversation_id'),
          data.get('version', 1), int(data.get('active', True)),
          data['created_at'], data['updated_at']))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def get_knowledge_entries(category=None, active=True):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT * FROM knowledge_entries WHERE active=?"
    params = [int(active)]
    if category: q += " AND category=?"; params.append(category)
    q += " ORDER BY updated_at DESC"
    cur.execute(q, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def get_knowledge_entry(entry_id: int):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM knowledge_entries WHERE id=?", (entry_id,))
    r = cur.fetchone()
    conn.close()
    return dict(r) if r else None

def update_knowledge_entry(entry_id: int, data: dict):
    conn = get_db()
    cur = conn.cursor()
    sets = ", ".join(f"{k}=?" for k in data)
    vals = list(data.values()) + [entry_id]
    cur.execute(f"UPDATE knowledge_entries SET {sets} WHERE id=?", vals)
    conn.commit()
    conn.close()

def count_knowledge_entries():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM knowledge_entries WHERE active=1")
    c = cur.fetchone()[0]
    conn.close()
    return c

# ── Knowledge Gap CRUD ──
def insert_knowledge_gap(data: dict) -> int:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO knowledge_gaps (conversation_id, question, current_kb_match,
                                     match_score, severity, status, detected_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (data['conversation_id'], data['question'], data.get('current_kb_match', ''),
          data.get('match_score', 0), data.get('severity', 'medium'),
          data.get('status', 'open'), data['detected_at']))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def get_knowledge_gaps(status=None):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT * FROM knowledge_gaps"
    params = []
    if status:
        q += " WHERE status=?"; params.append(status)
    q += " ORDER BY detected_at DESC"
    cur.execute(q, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def update_knowledge_gap(gap_id: int, data: dict):
    conn = get_db()
    cur = conn.cursor()
    sets = ", ".join(f"{k}=?" for k in data)
    vals = list(data.values()) + [gap_id]
    cur.execute(f"UPDATE knowledge_gaps SET {sets} WHERE id=?", vals)
    conn.commit()
    conn.close()

def count_knowledge_gaps(status=None):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT COUNT(*) FROM knowledge_gaps"
    params = []
    if status: q += " WHERE status=?"; params.append(status)
    cur.execute(q, params)
    c = cur.fetchone()[0]
    conn.close()
    return c

# ── Knowledge Patch CRUD ──
def insert_knowledge_patch(data: dict) -> int:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO knowledge_patches (gap_id, title, content, category, tags, status,
                                        reviewer, review_comment, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data['gap_id'], data['title'], data['content'], data.get('category', 'FAQ'),
          data.get('tags', '[]'), data.get('status', 'pending_review'),
          data.get('reviewer', ''), data.get('review_comment', ''), data['created_at']))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def get_knowledge_patches(status=None):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT * FROM knowledge_patches"
    params = []
    if status: q += " WHERE status=?"; params.append(status)
    q += " ORDER BY created_at DESC"
    cur.execute(q, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def update_knowledge_patch(patch_id: int, data: dict):
    conn = get_db()
    cur = conn.cursor()
    sets = ", ".join(f"{k}=?" for k in data)
    vals = list(data.values()) + [patch_id]
    cur.execute(f"UPDATE knowledge_patches SET {sets} WHERE id=?", vals)
    conn.commit()
    conn.close()

def count_knowledge_patches(status=None):
    conn = get_db()
    cur = conn.cursor()
    q = "SELECT COUNT(*) FROM knowledge_patches"
    params = []
    if status: q += " WHERE status=?"; params.append(status)
    cur.execute(q, params)
    c = cur.fetchone()[0]
    conn.close()
    return c

# ── Verification Report CRUD ──
def insert_verification_report(data: dict) -> int:
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO verification_reports (period_start, period_end, total_conversations,
            avg_score_before, avg_score_after, resolution_rate_before, resolution_rate_after,
            gaps_found, gaps_resolved, knowledge_entries_added, satisfaction_change, summary, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (data['period_start'], data['period_end'], data['total_conversations'],
          data['avg_score_before'], data['avg_score_after'], data['resolution_rate_before'],
          data['resolution_rate_after'], data['gaps_found'], data['gaps_resolved'],
          data['knowledge_entries_added'], data['satisfaction_change'], data['summary'],
          data['created_at']))
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid

def get_verification_reports(limit=10):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM verification_reports ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows
