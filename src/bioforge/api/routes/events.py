"""Server-Sent Events for real-time updates."""

import asyncio
import json
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from bioforge.api.deps import CurrentActiveUser, SessionDep
from bioforge.core.logging import get_logger
from bioforge.models import Job, Project

logger = get_logger(__name__)

router = APIRouter(prefix="/events", tags=["events"])


async def job_event_generator(
    job_id: int,
    user_id: int,
    session_factory,
) -> AsyncGenerator[str, None]:
    """
    Generate SSE events for job status updates.

    Yields events in SSE format until the job completes, fails, or is cancelled.
    """
    terminal_statuses = {"completed", "failed", "cancelled"}
    poll_interval = 2  # seconds
    max_duration = 3600  # 1 hour max connection
    elapsed = 0

    while elapsed < max_duration:
        try:
            # Create a new session for each poll to avoid stale data
            async with session_factory() as session:
                # Get job with ownership check
                result = await session.execute(
                    select(Job)
                    .join(Job.sample)
                    .join(Project)
                    .where(Job.id == job_id, Project.owner_id == user_id)
                )
                job = result.scalar_one_or_none()

                if not job:
                    yield f"event: error\ndata: {json.dumps({'error': 'Job not found or access denied'})}\n\n"
                    break

                # Build event data
                event_data = {
                    "id": job.id,
                    "status": job.status,
                    "progress": job.progress or 0,
                    "current_step": job.current_step,
                    "error_message": job.error_message,
                    "started_at": job.started_at.isoformat() if job.started_at else None,
                    "completed_at": job.completed_at.isoformat() if job.completed_at else None,
                }

                # Send event
                yield f"event: job_update\ndata: {json.dumps(event_data)}\n\n"

                # Stop if job reached terminal state
                if job.status in terminal_statuses:
                    yield f"event: complete\ndata: {json.dumps({'status': job.status})}\n\n"
                    break

        except Exception as e:
            logger.error("SSE event generation error", error=str(e), job_id=job_id)
            yield f"event: error\ndata: {json.dumps({'error': 'Internal error'})}\n\n"
            break

        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

    # Send final keepalive before closing
    yield f"event: close\ndata: {json.dumps({'reason': 'timeout' if elapsed >= max_duration else 'complete'})}\n\n"


@router.get("/jobs/{job_id}")
async def job_events(
    job_id: int,
    session: SessionDep,
    user: CurrentActiveUser,
) -> StreamingResponse:
    """
    Stream job status updates via Server-Sent Events.

    The stream will:
    - Send updates every 2 seconds while the job is running
    - Send a final 'complete' event when the job finishes
    - Close after 1 hour or when the job completes
    - Require authentication via Bearer token

    Events:
    - job_update: Regular status update with progress
    - complete: Job finished (completed/failed/cancelled)
    - error: An error occurred
    - close: Stream is closing
    """
    # Verify job exists and user has access
    result = await session.execute(
        select(Job)
        .join(Job.sample)
        .join(Project)
        .where(Job.id == job_id, Project.owner_id == user.id)
    )
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found or access denied",
        )

    # Get session factory for the generator
    from bioforge.db import get_session_context

    logger.info("SSE stream started", job_id=job_id, user_id=user.id)

    return StreamingResponse(
        job_event_generator(job_id, user.id, get_session_context),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


@router.get("/jobs")
async def all_jobs_events(
    session: SessionDep,
    user: CurrentActiveUser,
    status_filter: str = Query(None, description="Filter by job status"),
) -> StreamingResponse:
    """
    Stream updates for all user's jobs.

    Useful for dashboard to get real-time updates on all running jobs.
    """
    from bioforge.db import get_session_context

    async def all_jobs_generator() -> AsyncGenerator[str, None]:
        terminal_statuses = {"completed", "failed", "cancelled"}
        poll_interval = 5  # seconds
        max_duration = 3600  # 1 hour max

        elapsed = 0
        while elapsed < max_duration:
            try:
                async with get_session_context() as sess:
                    # Get all user's jobs
                    query = (
                        select(Job)
                        .join(Job.sample)
                        .join(Project)
                        .where(Project.owner_id == user.id)
                    )

                    if status_filter:
                        query = query.where(Job.status == status_filter)

                    result = await sess.execute(query)
                    jobs = result.scalars().all()

                    # Build event data
                    jobs_data = [
                        {
                            "id": job.id,
                            "status": job.status,
                            "progress": job.progress or 0,
                            "current_step": job.current_step,
                            "sample_id": job.sample_id,
                            "job_type": job.job_type,
                        }
                        for job in jobs
                    ]

                    yield f"event: jobs_update\ndata: {json.dumps({'jobs': jobs_data})}\n\n"

                    # Check if all jobs are in terminal state
                    active_jobs = [j for j in jobs if j.status not in terminal_statuses]
                    if not active_jobs and jobs:
                        yield f"event: all_complete\ndata: {json.dumps({'total': len(jobs)})}\n\n"

            except Exception as e:
                logger.error("SSE all jobs error", error=str(e))
                yield f"event: error\ndata: {json.dumps({'error': 'Internal error'})}\n\n"

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        yield f"event: close\ndata: {json.dumps({'reason': 'timeout'})}\n\n"

    return StreamingResponse(
        all_jobs_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
