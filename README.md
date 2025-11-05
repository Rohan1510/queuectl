![QueueCTL Banner](https://img.shields.io/badge/QueueCTL-Background%20Job%20Queue-blue?style=for-the-badge)
# **QueueCTL – CLI-Based Background Job Queue System**

QueueCTL is a lightweight, production-style **CLI job queue system** built using Python and SQLite.
It supports background job execution, worker processes, retries with exponential backoff, and a Dead Letter Queue (DLQ).

This project is submitted as part of the **Backend Developer Internship Assignment**.

---

# 🚀 **Features**

✅ Enqueue background jobs
✅ Multiple job states (pending, processing, completed, dead)
✅ Automatic retries for failed jobs
✅ **Exponential backoff** (`delay = base^attempts`)
✅ Dedicated **Dead Letter Queue (DLQ)**
✅ Worker process with job locking
✅ Configuration system (`max_retries`, `backoff_base`)
✅ Persistent SQLite storage
✅ Full CLI interface
✅ Retry DLQ jobs
✅ Job scheduling using `next_run_at`

---

# 📦 **Tech Stack**

* **Python 3.12**
* SQLite (persistent storage)
* Click (CLI framework)
* Subprocess (job execution)

---

# 🏗️ **Installation**

### ✅ 1. Clone the repository

```bash
git clone https://github.com/Rohan1510/queuectl.git
cd queuectl
```

### ✅ 2. Create a virtual environment

```bash
python -m venv venv
```

### ✅ 3. Activate the environment

**Windows**

```bash
venv\Scripts\activate
```

### ✅ 4. Install dependencies

```bash
pip install click
```

### ✅ 5. Initialize the database

```bash
python queuectl.py initdb
```

---

# 🧩 **Usage**

## ✅ 1. Enqueue Jobs

### Simple job:

```bash
python queuectl.py enqueue "{\"command\":\"echo hello\"}"
```

### Job with custom ID:

```bash
python queuectl.py enqueue "{\"id\":\"job1\",\"command\":\"sleep 2\"}"
```

---

# 👷 **Worker**

Start a worker that processes jobs:

```bash
python queuectl.py worker
```

The worker will:

✅ Fetch pending jobs
✅ Mark them as processing
✅ Execute command (shell)
✅ Retry failed jobs
✅ Apply exponential backoff
✅ Move permanently failed jobs to DLQ

---

# 🔁 **Retry Logic**

### Formula:

```
delay = backoff_base ^ attempts
```

Example (backoff_base = 3):

| Attempt | Delay  |
| ------- | ------ |
| 1       | 3 sec  |
| 2       | 9 sec  |
| 3       | 27 sec |

---

# ⚙️ **Configuration**

View current config:

```bash
python queuectl.py config get
```

Set configuration:

```bash
python queuectl.py config set max_retries 5
python queuectl.py config set backoff_base 3
```

---

# 📋 **List Jobs**

### List all jobs:

```bash
python queuectl.py list
```

### List only pending jobs:

```bash
python queuectl.py list --state pending
```

---

# 📊 **Status**

Shows summary of job states:

```bash
python queuectl.py status
```

Output example:

```
📊 Queue Status:
  pending: 0
  processing: 0
  completed: 3
  dead: 2
```

---

# 💀 **Dead Letter Queue**

### List dead jobs:

```bash
python queuectl.py dlq list
```

### Retry a dead job:

```bash
python queuectl.py dlq retry fail1
```

This moves it back to `pending`.

---

# 🧠 **Architecture Overview**

### ✅ Components

| Component        | Description                                                 |
| ---------------- | ----------------------------------------------------------- |
| **Jobs Table**   | Stores all job data (command, attempts, state, retry limit) |
| **Worker**       | Consumes pending jobs and executes them                     |
| **Config Table** | Stores global settings like retry limits & backoff base     |
| **DLQ**          | Stores jobs that exhausted their retries                    |
| **Scheduler**    | Uses `next_run_at` to delay retries                         |

---

### ✅ Job Lifecycle

```
pending → processing → completed
pending → processing → failed → pending (retry)
pending → processing → failed → dead (DLQ)
```

### ✅ Job Fields

```json
{
  "id": "uuid",
  "command": "echo hello",
  "state": "pending",
  "attempts": 0,
  "max_retries": 3,
  "created_at": "...",
  "updated_at": "...",
  "next_run_at": "...",
  "last_error": null
}
```

---

# 🧪 **Testing**

### ✅ Basic job

```bash
python queuectl.py enqueue "{\"command\":\"echo hi\"}"
python queuectl.py worker
```

### ✅ Failed job to DLQ

```bash
python queuectl.py enqueue "{\"command\":\"exit 1\"}"
python queuectl.py worker
python queuectl.py dlq list
```

### ✅ Retry DLQ job

```bash
python queuectl.py dlq retry <job_id>
python queuectl.py worker
```

---
# ✅ **Conclusion**

QueueCTL is a minimal, extensible, production-style job queue system built using Python.
It demonstrates:

✅ concurrency
✅ retry systems
✅ job scheduling
✅ clean CLI design
✅ database persistence

---

# ✅ **Author**

**Rohan**
GitHub: [https://github.com/Rohan1510](https://github.com/Rohan1510)
