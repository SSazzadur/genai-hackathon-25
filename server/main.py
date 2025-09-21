# api.py
from __future__ import annotations

import os
import json
import asyncio
import time
from typing import Any, Dict, Optional
from collections import OrderedDict

from fastapi import FastAPI, Body, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import APIKeyHeader
from anyio import to_thread
import asyncio

from agents import run_with_resume, CHECKPOINT_DIR, progress_tracker

app = FastAPI(
    title="Trip Planner API with Dual Modal Support",
    description="""
    CrewAI trip planner API with intelligent dual-modal API management and real-time progress tracking.
    
    Features:
    - Automatic API switching on rate limits/overloading (transparent to user)
    - Checkpoint-based resumption with API state persistence
    - Real-time progress tracking with Server-Sent Events (SSE)
    - Comprehensive error reporting with API diagnostics
    
    Endpoints:
    - POST /plan: Generate trip plan with real-time progress updates (stream=true) or final result only (stream=false)
    - GET /progress: Get current progress status (legacy endpoint, use streaming /plan instead)
    - GET /health: Basic health check
    
    The /plan endpoint now supports streaming mode by default:
    - Sends real-time progress updates as Server-Sent Events
    - Shows current agent and tool being used
    - Provides progress percentage
    - Delivers final result at completion
    """,
    version="2.1.0",
)

# CORS (open; tighten for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(CHECKPOINT_DIR, exist_ok=True)

# -----------------------------
# API Key auth via header
# -----------------------------
API_KEY_NAME = "X-API-Key"
API_KEY_HEADER = APIKeyHeader(name=API_KEY_NAME, auto_error=False)
SERVER_API_KEY = os.getenv("TRIP_API_KEY")  # set this in your env

def _require_api_key(api_key: str | None = Depends(API_KEY_HEADER)) -> str:
    if not SERVER_API_KEY:
        raise HTTPException(status_code=500, detail="Server misconfigured: TRIP_API_KEY not set.")
    if not api_key or api_key != SERVER_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")
    return api_key

# -----------------------------
# Helpers
# -----------------------------
def _sort_keys_recursive(obj: Any):
    """Return a copy of obj with all dict keys ordered A→Z. Lists keep their original order."""
    if isinstance(obj, dict):
        return OrderedDict((k, _sort_keys_recursive(obj[k])) for k in sorted(obj.keys()))
    if isinstance(obj, list):
        return [_sort_keys_recursive(v) for v in obj]
    return obj

def _read_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# -----------------------------
# Health Check Route
# -----------------------------
@app.get("/health")
async def health_check():
    """
    Simple health check endpoint (no auth required).
    """
    return JSONResponse(content={
        "status": "healthy",
        "service": "Trip Planner API",
        "version": "2.0.0"
    })

@app.get("/progress")
async def get_progress(_: str = Depends(_require_api_key)):
    """
    Get real-time progress of trip planning including current agent and tool being used.
    Useful for UI to show live progress to users.
    """
    progress_status = progress_tracker.get_status()
    return JSONResponse(content={
        "progress": progress_status,
        "status": "in_progress" if progress_status["current_agent"] else "idle"
    })

# -----------------------------
# Main Route
# -----------------------------
@app.post("/plan")
async def generate_plan(
    trip_payload: Dict[str, Any] = Body(..., description="TripRequest payload."),
    fresh: bool = True,
    stream: bool = True,  # New parameter to control streaming
    _: str = Depends(_require_api_key),  # enforce API key
):
    """
    Run the pipeline and return either:
    1. Real-time progress updates via Server-Sent Events (if stream=true)
    2. Final result only (if stream=false)
    
    The response includes all dictionary keys sorted alphabetically (A→Z).
    
    Dual API management happens automatically behind the scenes:
    - Automatically switches APIs on rate limits/overloading
    - Preserves API state across requests via checkpoints
    - User doesn't need to manage APIs manually
    
    With streaming enabled, you'll receive:
    - Real-time progress updates as SSE events
    - Current agent and tool being used
    - Progress percentage
    - Final result at the end
    """
    
    if stream:
        # Return streaming response with progress updates
        return StreamingResponse(
            _stream_trip_planning(trip_payload, fresh),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "*",
            }
        )
    else:
        # Return final result only (original behavior)
        return await _generate_plan_sync(trip_payload, fresh)

async def _stream_trip_planning(trip_payload: Dict[str, Any], fresh: bool):
    """
    Stream real-time progress updates during trip planning.
    """
    try:
        # Start the planning process in a separate task
        planning_task = asyncio.create_task(
            to_thread.run_sync(lambda: run_with_resume(trip_payload=trip_payload, fresh=fresh))
        )
        
        # Stream progress updates
        last_progress = {}
        while not planning_task.done():
            current_progress = progress_tracker.get_status()
            
            # Only send update if progress changed
            if current_progress != last_progress:
                progress_event = {
                    "type": "progress",
                    "data": current_progress,
                    "timestamp": time.time()
                }
                yield f"data: {json.dumps(progress_event)}\n\n"
                last_progress = current_progress.copy()
            
            # Check every 500ms
            await asyncio.sleep(0.5)
        
        # Wait for planning to complete
        await planning_task
        
        # Send final result
        out_path = os.path.join(CHECKPOINT_DIR, "final_trip_plan.json")
        if not os.path.isfile(out_path):
            error_event = {
                "type": "error",
                "data": {"error": "final_trip_plan.json was not produced"},
                "timestamp": time.time()
            }
            yield f"data: {json.dumps(error_event)}\n\n"
            return

        data = await to_thread.run_sync(lambda: _read_json(out_path))
        sorted_data = _sort_keys_recursive(data)
        
        final_progress = progress_tracker.get_status()
        
        result_event = {
            "type": "result",
            "data": {
                **sorted_data,
                "meta": {
                    "generation_complete": True,
                    "progress_summary": {
                        "total_tasks": final_progress["total_tasks"],
                        "completed_tasks": final_progress["completed_tasks"],
                        "progress_percent": 100
                    }
                }
            },
            "timestamp": time.time()
        }
        yield f"data: {json.dumps(result_event)}\n\n"
        
        # Send completion signal
        completion_event = {
            "type": "complete",
            "data": {"message": "Trip planning completed successfully"},
            "timestamp": time.time()
        }
        yield f"data: {json.dumps(completion_event)}\n\n"
        
    except Exception as e:
        current_progress = progress_tracker.get_status()
        error_event = {
            "type": "error",
            "data": {
                "error": str(e),
                "progress_at_failure": current_progress
            },
            "timestamp": time.time()
        }
        yield f"data: {json.dumps(error_event)}\n\n"

async def _generate_plan_sync(trip_payload: Dict[str, Any], fresh: bool):
    """
    Original synchronous planning (for backward compatibility).
    """
    try:
        # Run the (blocking) pipeline off the event loop
        await to_thread.run_sync(lambda: run_with_resume(trip_payload=trip_payload, fresh=fresh))

        out_path = os.path.join(CHECKPOINT_DIR, "final_trip_plan.json")
        if not os.path.isfile(out_path):
            raise HTTPException(status_code=500, detail="final_trip_plan.json was not produced.")

        data = await to_thread.run_sync(lambda: _read_json(out_path))
        sorted_data = _sort_keys_recursive(data)
        
        final_progress = progress_tracker.get_status()
        
        response_data = {
            **sorted_data,
            "meta": {
                "generation_complete": True,
                "progress_summary": {
                    "total_tasks": final_progress["total_tasks"],
                    "completed_tasks": final_progress["completed_tasks"],
                    "progress_percent": 100
                }
            }
        }
        
        return JSONResponse(content=response_data)
        
    except Exception as e:
        current_progress = progress_tracker.get_status()
        error_detail = {
            "error": str(e),
            "progress_at_failure": current_progress
        }
        raise HTTPException(status_code=500, detail=error_detail)

# -----------------------------
# Dev server
# -----------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )
