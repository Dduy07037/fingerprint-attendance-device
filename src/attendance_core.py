import sqlite3
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "private" / "attendance_demo.db"

def initialize(conn):
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS students (
        student_id TEXT PRIMARY KEY,
        template_slot INTEGER UNIQUE,
        enrolled_at TEXT
    );

    CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY,
        status TEXT NOT NULL
            CHECK(status IN ('OPEN', 'CLOSED'))
    );

    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        student_id TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        verification_mode TEXT NOT NULL,
        FOREIGN KEY(session_id)
            REFERENCES sessions(session_id),
        FOREIGN KEY(student_id)
            REFERENCES students(student_id),
        UNIQUE(session_id, student_id)
    );
    """)

def record_attendance(conn, student_id, session_id, matched):
    # IMPORTANT: matched is simulated for this test only.
    if matched is not True:
        return "REJECTED_NO_MATCH"

    student = conn.execute(
        "SELECT 1 FROM students WHERE student_id = ?",
        (student_id,)
    ).fetchone()

    if student is None:
        return "REJECTED_UNKNOWN_STUDENT"

    session = conn.execute(
        "SELECT status FROM sessions WHERE session_id = ?",
        (session_id,)
    ).fetchone()

    if session is None:
        return "REJECTED_UNKNOWN_SESSION"

    if session[0] != "OPEN":
        return "REJECTED_SESSION_CLOSED"

    timestamp = datetime.now(timezone.utc).isoformat()

    with conn:
        cursor = conn.execute("""
            INSERT INTO attendance (
                session_id, student_id,
                recorded_at, verification_mode
            )
            VALUES (?, ?, ?, 'SIMULATION')
            ON CONFLICT(session_id, student_id)
            DO NOTHING
        """, (session_id, student_id, timestamp))

    if cursor.rowcount == 0:
        return "REJECTED_DUPLICATE"

    return "ATTENDANCE_RECORDED"

def run_tests():
    # In-memory test database, not real student records.
    conn = sqlite3.connect(":memory:")
    initialize(conn)

    conn.execute(
        "INSERT INTO students(student_id) VALUES (?)",
        ("DEMO001",)
    )

    conn.execute(
        "INSERT INTO sessions VALUES (?, ?)",
        ("SESSION01", "OPEN")
    )

    conn.execute(
        "INSERT INTO sessions VALUES (?, ?)",
        ("SESSION02", "CLOSED")
    )

    cases = [
        (
            "NO MATCH",
            "DEMO001", "SESSION01", False,
            "REJECTED_NO_MATCH"
        ),
        (
            "FIRST ATTENDANCE",
            "DEMO001", "SESSION01", True,
            "ATTENDANCE_RECORDED"
        ),
        (
            "DUPLICATE",
            "DEMO001", "SESSION01", True,
            "REJECTED_DUPLICATE"
        ),
        (
            "UNKNOWN STUDENT",
            "UNKNOWN", "SESSION01", True,
            "REJECTED_UNKNOWN_STUDENT"
        ),
        (
            "CLOSED SESSION",
            "DEMO001", "SESSION02", True,
            "REJECTED_SESSION_CLOSED"
        )
    ]

    print("\n=== GROUP14 ATTENDANCE TESTS ===")

    for name, student, session, matched, expected in cases:
        actual = record_attendance(
            conn, student, session, matched
        )

        assert actual == expected, (
            f"{name}: expected {expected}, got {actual}"
        )

        print(f"PASS: {name} -> {actual}")

    count = conn.execute(
        "SELECT COUNT(*) FROM attendance"
    ).fetchone()[0]

    assert count == 1
    print(f"PASS: DATABASE RECORD COUNT = {count}")

    conn.close()

def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        initialize(conn)

    print("=== GROUP14 SQLITE ATTENDANCE ===")
    print("DATABASE:", DB_PATH)
    print("PASS: DATABASE SCHEMA READY")

    run_tests()

    print("\nALL ATTENDANCE TESTS PASSED")
    print("NOTE: MATCH RESULTS WERE SIMULATED")
    print("REAL FINGERPRINT MATCHING NOT YET CONNECTED")

if __name__ == "__main__":
    main()
