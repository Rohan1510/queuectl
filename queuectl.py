import click
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta

DB_PATH = "queue.db"


# ----------------------------
# UTILS
# ----------------------------
def now_iso():
    return datetime.utcnow().isoformat() + "Z"


# ----------------------------
# INIT DB
# ----------------------------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Jobs table
    c.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            command TEXT NOT NULL,
            state TEXT NOT NULL,
            attempts INTEGER NOT NULL,
            max_retries INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            next_run_at TEXT NOT NULL,
            worker_id TEXT,
            last_error TEXT
        )
    """)

    # Config table
    c.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    # Default config values
    defaults = {
        "max_retries": "3",
        "backoff_base": "2"
    }

    for key, value in defaults.items():
        c.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", (key, value))

    conn.commit()
    conn.close()


# ----------------------------
# CLI GROUP ROOT
# ----------------------------
@click.group()
def cli():
    """QueueCTL - CLI Job Queue System"""
    pass


# ----------------------------
# INIT COMMAND
# ----------------------------
@cli.command()
def initdb():
    init_db()
    click.echo("✅ Database initialized successfully.")


# ----------------------------
# HELLO CHECK
# ----------------------------
@cli.command()
def hello():
    print("QueueCTL is working!")


# ----------------------------
# ENQUEUE COMMAND
# ----------------------------
@cli.command()
@click.argument("job_json")
def enqueue(job_json):
    """Add a new job to the queue."""
    init_db()
    import json, uuid

    try:
        job = json.loads(job_json)
    except:
        click.echo("❌ Invalid JSON format!")
        return

    job_id = job.get("id", str(uuid.uuid4()))
    command = job.get("command")

    if not command:
        click.echo("❌ Missing 'command' field in job.")
        return

    max_retries = job.get("max_retries", 3)
    now = now_iso()

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        INSERT INTO jobs (
            id, command, state, attempts, max_retries,
            created_at, updated_at, next_run_at,
            worker_id, last_error
        )
        VALUES (?, ?, 'pending', 0, ?, ?, ?, ?, NULL, NULL)
    """, (job_id, command, max_retries, now, now, now))

    conn.commit()
    conn.close()

    click.echo(f"✅ Job '{job_id}' enqueued successfully.")


# ----------------------------
# CONFIG COMMANDS
# ----------------------------
@cli.group()
def config():
    """Manage QueueCTL configuration."""
    pass


@config.command("get")
def config_get():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT key, value FROM config")
    rows = c.fetchall()
    conn.close()

    click.echo("⚙️ Current configuration:")
    for key, value in rows:
        click.echo(f"  {key}: {value}")


@config.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key, value):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("UPDATE config SET value=? WHERE key=?", (value, key))
    if c.rowcount == 0:
        click.echo("❌ Unknown config key.")
    else:
        click.echo(f"✅ Updated {key} = {value}")

    conn.commit()
    conn.close()


# ----------------------------
# CONFIG FETCH FUNCTION
# ----------------------------
def get_config():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT key, value FROM config")
    rows = c.fetchall()
    conn.close()

    cfg = {}
    for key, value in rows:
        try:
            cfg[key] = int(value)
        except:
            cfg[key] = value
    return cfg


# ----------------------------
# FETCH JOB (RESPECTS next_run_at)
# ----------------------------
def fetch_pending_job():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id, command, attempts, max_retries
        FROM jobs
        WHERE state='pending'
          AND next_run_at <= ?
        ORDER BY created_at
        LIMIT 1
    """, (now_iso(),))
    row = c.fetchone()
    conn.close()
    return row


# ----------------------------
# UPDATE JOB STATE
# ----------------------------
def update_job_state(job_id, state, attempts=None, error=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    now = now_iso()

    if attempts is not None:
        c.execute("""
            UPDATE jobs
            SET state=?, attempts=?, updated_at=?, last_error=?
            WHERE id=?
        """, (state, attempts, now, error, job_id))
    else:
        c.execute("""
            UPDATE jobs
            SET state=?, updated_at=?, last_error=?
            WHERE id=?
        """, (state, now, error, job_id))

    conn.commit()
    conn.close()


# ----------------------------
# LIST JOBS COMMAND
# ----------------------------
@cli.command()
@click.option("--state", default=None, help="Filter jobs by state")
def list(state):
    """List jobs optionally filtered by state."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    if state:
        c.execute("SELECT id, command, state, attempts, max_retries FROM jobs WHERE state=?", (state,))
    else:
        c.execute("SELECT id, command, state, attempts, max_retries FROM jobs")

    rows = c.fetchall()
    conn.close()

    if not rows:
        click.echo("No jobs found.")
        return

    for row in rows:
        job_id, command, st, attempts, max_retries = row
        click.echo(f"[{st}] {job_id} | attempts={attempts}/{max_retries} | cmd={command}")


# ----------------------------
# STATUS COMMAND
# ----------------------------
@cli.command()
def status():
    """Show summary of job states."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    states = ["pending", "processing", "completed", "dead"]
    summary = {}

    for s in states:
        c.execute("SELECT COUNT(*) FROM jobs WHERE state=?", (s,))
        summary[s] = c.fetchone()[0]

    conn.close()

    click.echo("📊 Queue Status:")
    for s, count in summary.items():
        click.echo(f"  {s}: {count}")


# ----------------------------
# DLQ COMMANDS
# ----------------------------
@cli.group()
def dlq():
    """Dead Letter Queue management."""
    pass


@dlq.command("list")
def dlq_list():
    """List dead jobs."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, command, attempts, max_retries, last_error FROM jobs WHERE state='dead'")
    rows = c.fetchall()
    conn.close()

    if not rows:
        click.echo("✅ DLQ is empty.")
        return

    click.echo("💀 Dead Letter Queue:")
    for row in rows:
        job_id, command, attempts, max_retries, last_error = row
        click.echo(f"{job_id} | attempts={attempts}/{max_retries} | cmd={command} | error={last_error}")


@dlq.command("retry")
@click.argument("job_id")
def dlq_retry(job_id):
    """Retry a dead job by moving it back to pending."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT id FROM jobs WHERE id=? AND state='dead'", (job_id,))
    row = c.fetchone()

    if not row:
        click.echo("❌ No such dead job.")
        conn.close()
        return

    now = now_iso()

    c.execute("""
        UPDATE jobs
        SET state='pending', attempts=0, updated_at=?, next_run_at=?, last_error=NULL
        WHERE id=?
    """, (now, now, job_id))

    conn.commit()
    conn.close()

    click.echo(f"✅ Job {job_id} moved back to pending queue.")


# ----------------------------
# WORKER COMMAND
# ----------------------------
@cli.command()
def worker():
    """Start a worker that processes jobs."""
    click.echo("👷 Worker started. Waiting for jobs...")

    while True:
        job = fetch_pending_job()
        if not job:
            time.sleep(1)
            continue

        job_id, command, attempts, job_max_retries = job

        cfg = get_config()
        cfg_max_retries = cfg["max_retries"]
        backoff_base = cfg["backoff_base"]

        max_r = min(job_max_retries, cfg_max_retries)

        click.echo(f"➡️ Processing job: {job_id} | command: {command}")

        update_job_state(job_id, "processing", attempts)

        try:
            result = subprocess.run(command, shell=True)
            exit_code = result.returncode
        except:
            exit_code = 1

        if exit_code == 0:
            click.echo(f"✅ Job {job_id} completed.")
            update_job_state(job_id, "completed")
        else:
            attempts += 1

            if attempts > max_r:
                click.echo(f"💀 Job {job_id} moved to DLQ.")
                update_job_state(job_id, "dead", attempts, "Max retries exceeded")
            else:
                delay = backoff_base ** attempts
                next_run = (datetime.utcnow() + timedelta(seconds=delay)).isoformat() + "Z"

                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("""
                    UPDATE jobs
                    SET state='pending', attempts=?, updated_at=?, next_run_at=?, last_error=?
                    WHERE id=?
                """, (attempts, now_iso(), next_run, "Failed", job_id))
                conn.commit()
                conn.close()

                click.echo(f"⏳ Job {job_id} retry scheduled in {delay} seconds.")


# ----------------------------
# MAIN ENTRY
# ----------------------------
if __name__ == "__main__":
    cli()
