# NotifyHub - Notification Platform

notification system built with FastAPI.

Current scope:

- FastAPI project
- Basic Python package setup
- Create notification endpoint
- List notifications endpoint
- Get notification by ID endpoint
- SQLAlchemy async persistence with PostgreSQL
- Redis queue integration for newly created notifications
- Worker process that consumes queued notifications
- Retry tracking with exponential backoff and a dead state
- Scheduled notifications with a scheduler process
- Attempt history for worker processing
- Cancel and manual retry endpoints
- Worker guards for cancelled jobs and invalid Redis messages

Start PostgreSQL and Redis locally before running the app.

Default connection settings:

```text
PostgreSQL: postgresql+asyncpg://notification:notification@localhost:5432/notification_system
Redis: redis://localhost:6379/0
```

Apply database migrations:

```bash
alembic upgrade head
```

Run the API:

```bash
pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
```

Open the dashboard:

```text
http://127.0.0.1:8000/
```

Run the worker in a second terminal:

```bash
python -m app.worker
```

Run the scheduler in another terminal:

```bash
python -m app.scheduler
```
