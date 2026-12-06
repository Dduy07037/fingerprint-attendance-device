"""SQLite storage, extending the original students/sessions/attendance design.

The original DB is never opened for writing. Each mode has its own database.
Connections are short lived so GUI worker threads do not share connections.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import csv
import json
from pathlib import Path
import re
import sqlite3
import unicodedata


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    if not isinstance(value,str):
        raise ValueError('Enter an ID containing 3-32 letters, digits, underscore or hyphen')
    value = value.strip().upper()
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9_-]{2,31}',value):
        raise ValueError('ID must contain 3-32 letters, digits, underscore or hyphen')
    return value


def csv_safe(value):
    # A spreadsheet must not execute user-entered names as a formula.
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@','\t','\r')):
        return "'"+value
    return value


class Database:
    def __init__(self,path,mode):
        if mode not in ('SIMULATION','REAL_ELAN_EXPERIMENTAL'):
            raise ValueError('Invalid data mode')
        self.path,self.mode = Path(path),mode
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS students(
              student_id TEXT PRIMARY KEY, name TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS participants(
              participant_id TEXT PRIMARY KEY, phase TEXT NOT NULL CHECK(phase IN ('development','pilot','evaluation')),
              consent_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS templates(
              student_id TEXT NOT NULL REFERENCES students ON DELETE CASCADE,
              method TEXT NOT NULL CHECK(method IN ('BASELINE','SCREENING')),
              participant_id TEXT NOT NULL REFERENCES participants,
              finger TEXT NOT NULL, template BLOB NOT NULL, created_at TEXT NOT NULL,
              q1 REAL NOT NULL,q2 REAL NOT NULL,pair_score REAL NOT NULL,
              version TEXT NOT NULL,config TEXT NOT NULL,PRIMARY KEY(student_id,method));
            CREATE TABLE IF NOT EXISTS sessions(
              session_id TEXT PRIMARY KEY,title TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('OPEN','CLOSED')));
            CREATE TABLE IF NOT EXISTS attendance(
              id INTEGER PRIMARY KEY AUTOINCREMENT,session_id TEXT NOT NULL REFERENCES sessions,
              student_id TEXT NOT NULL REFERENCES students,recorded_at TEXT NOT NULL,
              verification_mode TEXT NOT NULL,score REAL NOT NULL,threshold REAL NOT NULL,
              UNIQUE(session_id,student_id));
            CREATE TABLE IF NOT EXISTS events(
              id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL,kind TEXT NOT NULL,status TEXT NOT NULL,
              student_id TEXT,details TEXT NOT NULL,mode TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS trials(
              trial_id TEXT PRIMARY KEY,timestamp TEXT NOT NULL,phase TEXT NOT NULL,
              participant_id TEXT NOT NULL REFERENCES participants,actual_finger TEXT NOT NULL,
              claimed_id TEXT,method TEXT NOT NULL,level INTEGER NOT NULL,condition TEXT NOT NULL,
              truth TEXT NOT NULL,status TEXT NOT NULL,score REAL,threshold REAL,Q REAL,
              acquisition_ms REAL NOT NULL,analysis_ms REAL NOT NULL,matching_ms REAL NOT NULL,
              total_ms REAL NOT NULL,mode TEXT NOT NULL,config TEXT NOT NULL,error TEXT NOT NULL);
            PRAGMA user_version=1;
            ''')
            saved = c.execute("SELECT value FROM settings WHERE key='mode'").fetchone()
            if saved and saved[0] != mode:
                raise ValueError('Cannot mix real and simulation databases')
            c.execute("INSERT OR IGNORE INTO settings VALUES ('mode',?)",(mode,))

    @contextmanager
    def connect(self):
        c = sqlite3.connect(self.path,timeout=10)
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        c.execute('PRAGMA secure_delete=ON')
        try:
            with c:
                yield c
        finally:
            c.close()

    def query(self,sql,args=()):
        with self.connect() as c:
            return [dict(r) for r in c.execute(sql,args)]

    def setting(self,key,value=None):
        with self.connect() as c:
            if value is not None:
                c.execute('INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(key,value))
            row=c.execute('SELECT value FROM settings WHERE key=?',(key,)).fetchone()
            return row[0] if row else None

    def add_student(self,sid,name=''):
        sid=identifier(sid)
        if len(name)>120:
            raise ValueError('Name is too long')
        with self.connect() as c:
            c.execute('INSERT INTO students VALUES (?,?,?)',(sid,name.strip(),now()))

    def students(self,search=''):
        rows=self.query('''SELECT s.student_id,s.name,
            COALESCE(group_concat(t.method, ', '),'NOT ENROLLED') AS fingerprint
            FROM students s LEFT JOIN templates t USING(student_id)
            GROUP BY s.student_id ORDER BY s.student_id''')
        # SQLite lower() is ASCII-only. The small local roster can be searched
        # in Python so ĐỨC / đức / duc and accented Vietnamese names agree.
        def searchable(value):
            value=unicodedata.normalize('NFKD',str(value).casefold().replace('đ','d'))
            return ''.join(c for c in value if not unicodedata.combining(c))
        term=searchable(search or '').strip()
        return [r for r in rows if term in searchable(r['student_id']) or term in searchable(r['name'])]

    def update_student(self,sid,name):
        if len(name)>120:
            raise ValueError('Name is too long')
        with self.connect() as c:
            if c.execute('UPDATE students SET name=? WHERE student_id=?',(name.strip(),identifier(sid))).rowcount!=1:
                raise ValueError('Unknown student')

    def delete_student(self,sid):
        sid=identifier(sid)
        with self.connect() as c:
            if c.execute('SELECT 1 FROM attendance WHERE student_id=?',(sid,)).fetchone():
                raise ValueError('Attendance history exists; delete fingerprint or anonymize name instead')
            if c.execute('DELETE FROM students WHERE student_id=?',(sid,)).rowcount!=1:
                raise ValueError('Unknown student')

    def participant(self,pid,phase,consent):
        pid=identifier(pid)
        if not consent:
            raise ValueError('Explicit participant consent is required')
        if not re.fullmatch(r'P\d{2,4}',pid):
            raise ValueError('Use an anonymous participant ID such as P01')
        if phase not in ('development','pilot','evaluation'):
            raise ValueError('Select development, pilot or evaluation phase')
        with self.connect() as c:
            old=c.execute('SELECT phase FROM participants WHERE participant_id=?',(pid,)).fetchone()
            if old and old[0]!=phase:
                raise ValueError('Participant already assigned to another phase; prevents phase leakage')
            c.execute('INSERT OR IGNORE INTO participants VALUES (?,?,?)',(pid,phase,now()))
        return pid

    def create_session(self,sid,title=''):
        with self.connect() as c:
            c.execute("INSERT INTO sessions VALUES (?,?,'CLOSED')",(identifier(sid),title[:120]))

    def session_status(self,sid,status):
        if status not in ('OPEN','CLOSED'):
            raise ValueError('Invalid session status')
        with self.connect() as c:
            if c.execute('UPDATE sessions SET status=? WHERE session_id=?',(status,identifier(sid))).rowcount!=1:
                raise ValueError('Unknown session')

    def precheck(self,sid,session):
        with self.connect() as c:
            if not c.execute('SELECT 1 FROM students WHERE student_id=?',(sid,)).fetchone():
                return 'UNKNOWN_STUDENT'
            row=c.execute('SELECT status FROM sessions WHERE session_id=?',(session,)).fetchone()
            if not row:
                return 'UNKNOWN_SESSION'
            if row[0]!='OPEN':
                return 'SESSION_CLOSED'
            if c.execute('SELECT 1 FROM attendance WHERE session_id=? AND student_id=?',(session,sid)).fetchone():
                return 'DUPLICATE'
        return ''

    def commit_verified(self,sid,session,score,threshold,reference=None):
        """Internal write used only after the service computes a live match.

        Local DB owner can edit code/data: this is not a tamper-proof trust boundary.
        """
        if not score >= threshold:
            return 'NO_MATCH'
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT status FROM sessions WHERE session_id=?',(session,)).fetchone()
            if not row:
                return 'UNKNOWN_SESSION'
            if row[0]!='OPEN':
                return 'SESSION_CLOSED'
            if not c.execute('SELECT 1 FROM students WHERE student_id=?',(sid,)).fetchone():
                return 'UNKNOWN_STUDENT'
            if reference is not None:
                method,created_at=reference
                current=c.execute('SELECT created_at FROM templates WHERE student_id=? AND method=?',(sid,method)).fetchone()
                if not current or current['created_at']!=created_at:
                    return 'TEMPLATE_CHANGED'
            result=c.execute('''INSERT INTO attendance(session_id,student_id,recorded_at,verification_mode,score,threshold)
              VALUES (?,?,?,?,?,?) ON CONFLICT(session_id,student_id) DO NOTHING''',(session,sid,now(),self.mode,score,threshold))
            return 'ATTENDANCE_RECORDED' if result.rowcount else 'DUPLICATE'

    def save_template(self,row):
        with self.connect() as c:
            # A draft opened before evaluation must not replace references later.
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM trials WHERE phase='evaluation' LIMIT 1").fetchone():
                raise ValueError('Evaluation started: templates frozen to prevent changing references mid-study')
            sid,method,pid,finger=row[:4]
            other=c.execute('SELECT participant_id,finger FROM templates WHERE student_id=? AND method<>?',(sid,method)).fetchone()
            if other and (other['participant_id'],other['finger'])!=(pid,finger):
                raise ValueError('Both methods must use the same participant and finger; delete both fingerprints before reassigning this student')
            c.execute('''INSERT INTO templates VALUES (?,?,?,?,?,?,?,?,?,?,?)
              ON CONFLICT(student_id,method) DO UPDATE SET participant_id=excluded.participant_id,
              finger=excluded.finger,template=excluded.template,created_at=excluded.created_at,
              q1=excluded.q1,q2=excluded.q2,pair_score=excluded.pair_score,version=excluded.version,config=excluded.config''',row)

    def template(self,sid,method):
        sid=identifier(sid)
        rows=self.query('SELECT * FROM templates WHERE student_id=? AND method=?',(sid,method))
        if not rows:
            raise ValueError('TEMPLATE_NOT_FOUND: enroll this student and method first')
        return rows[0]

    def delete_templates(self,sid):
        sid=identifier(sid)
        with self.connect() as c:
            if not c.execute('SELECT 1 FROM students WHERE student_id=?',(sid,)).fetchone():
                raise ValueError('Unknown student')
            c.execute('DELETE FROM templates WHERE student_id=?',(sid,))
        # No raw images or separate template files exist. Backups must be handled separately.

    def event(self,kind,status,sid='',details=None):
        with self.connect() as c:
            c.execute('INSERT INTO events(timestamp,kind,status,student_id,details,mode) VALUES (?,?,?,?,?,?)',(now(),kind,status,sid,json.dumps(details or {},ensure_ascii=False),self.mode))

    def trial(self,row):
        with self.connect() as c:
            cols=list(row)
            c.execute('INSERT INTO trials('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',tuple(row.values()))

    def export(self,table,path):
        if table not in ('attendance','events','trials','students','sessions','participants'):
            raise ValueError('Table cannot be exported (templates are never exported)')
        with self.connect() as c, Path(path).open('w',newline='',encoding='utf-8-sig') as f:
            cursor=c.execute('SELECT * FROM '+table)
            writer=csv.writer(f)
            writer.writerow([d[0] for d in cursor.description]+['dataset_mode'])
            for row in cursor:
                writer.writerow([csv_safe(v) for v in row]+[self.mode])
