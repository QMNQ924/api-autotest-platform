import asyncio
import logging
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import database
from app.models import Environment, Schedule
from app.services.runner import enabled_cases, run_batch

logger = logging.getLogger(__name__)
OFFSET = timedelta(hours=8)


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def next_run(plan: Schedule, now: datetime) -> datetime:
    local = now + OFFSET
    daily = plan.frequency == "daily"
    candidate = local.replace(hour=plan.hour if daily else local.hour,
                              minute=plan.minute, second=0, microsecond=0)
    if candidate <= local:
        candidate += timedelta(days=1) if daily else timedelta(hours=1)
    return candidate - OFFSET


def run_due(project_id: int, now: datetime):
    try:
        with Session(database.engine) as db:
            plan = db.get(Schedule, project_id)
            if not plan or not plan.next_run_at or plan.next_run_at > now:
                return
            env_id = plan.environment_id
            # Claim this occurrence before making HTTP requests. Collapse missed periods.
            claim = db.execute(update(Schedule).where(
                Schedule.project_id == project_id, Schedule.next_run_at == plan.next_run_at,
                Schedule.environment_id == env_id,
            ).values(next_run_at=next_run(plan, now)))
            db.commit()
            if claim.rowcount != 1:
                return
            env = db.get(Environment, env_id)
            cases = enabled_cases(db, project_id)
            if env and env.project_id == project_id and cases:
                run_batch(db, cases, env, timeout=10, concurrency=5, trigger="scheduled")
    except Exception:
        logger.exception("项目 %s 定时运行异常", project_id)


class Scheduler:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.active: dict[int, Future] = {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.pool.shutdown(wait=True, cancel_futures=True)

    def tick(self, now: datetime):
        self.active = {key: job for key, job in self.active.items() if not job.done()}
        with Session(database.engine) as db:
            due = db.scalars(select(Schedule.project_id).where(
                Schedule.next_run_at <= now
            ).order_by(Schedule.next_run_at)).all()
        for project_id in due:
            if project_id not in self.active:
                self.active[project_id] = self.pool.submit(run_due, project_id, now)


async def poll(jobs: Scheduler, stop: asyncio.Event):
    while not stop.is_set():
        try:
            await asyncio.to_thread(jobs.tick, utcnow())
        except Exception:
            logger.exception("读取定时任务失败")
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)
        except TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app):
    with Scheduler() as jobs:
        stop = asyncio.Event()
        task = asyncio.create_task(poll(jobs, stop))
        try:
            yield
        finally:
            stop.set()
            await task
