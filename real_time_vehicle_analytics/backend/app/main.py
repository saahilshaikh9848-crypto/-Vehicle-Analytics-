import os
from datetime import datetime, timezone
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row

DB = os.getenv("DATABASE_URL", "postgresql://vehicle_user:vehicle_dev_password@localhost:5432/vehicle_analytics")
app = FastAPI(title="Real-Time Vehicle Analytics API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])

def db():
    return psycopg.connect(DB, row_factory=dict_row)

class Event(BaseModel):
    vehicle_id: int
    vehicle_type: str = Field(min_length=1, max_length=32)
    color: str = Field(default="unknown", max_length=32)
    direction: Literal["left_to_right", "right_to_left", "top_to_bottom", "bottom_to_top", "unknown"] = "unknown"
    confidence: float | None = Field(default=None, ge=0, le=1)
    camera_id: str = "camera-01"
    event_time: datetime

@app.get("/health")
def health():
    try:
        with db() as conn:
            conn.execute("SELECT 1")
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(503, str(exc))

@app.post("/api/events", status_code=201)
def add_event(event: Event):
    try:
        with db() as conn:
            row = conn.execute(
                """INSERT INTO detection_events(vehicle_id,vehicle_type,color,direction,confidence,camera_id,event_time)
                   VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                (event.vehicle_id,event.vehicle_type,event.color,event.direction,event.confidence,event.camera_id,event.event_time)
            ).fetchone()
        return row
    except Exception as exc:
        raise HTTPException(500, str(exc))

@app.get("/api/events")
def events(limit: int = Query(50, ge=1, le=500)):
    with db() as conn:
        return conn.execute("SELECT * FROM detection_events ORDER BY event_time DESC LIMIT %s", (limit,)).fetchall()

@app.get("/api/summary")
def summary():
    with db() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM detection_events").fetchone()["n"]
        colors = conn.execute("SELECT color AS label, COUNT(*) AS count FROM detection_events GROUP BY color ORDER BY count DESC").fetchall()
        types = conn.execute("SELECT vehicle_type AS label, COUNT(*) AS count FROM detection_events GROUP BY vehicle_type ORDER BY count DESC").fetchall()
        recent = conn.execute("SELECT COUNT(*) AS n FROM detection_events WHERE event_time > NOW() - INTERVAL '1 hour'").fetchone()["n"]
    return {"total_vehicles": total, "last_hour": recent, "by_color": colors, "by_type": types, "server_time": datetime.now(timezone.utc)}
