
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
import sqlite3
import json
import os
import asyncio

app = FastAPI(
    title="Restaurant Vision AI API",
    description="Restaurant occupancy and seating analytics API",
    version="2.0.0"
)

DB_PATH = "restaurant_analytics.db"

REQUIRED_TABLES = {
    "occupancy_events",
    "seating_sessions",
    "table_current_status",
    "table_summary"
}


def fetch_data(query):
    if not os.path.exists(DB_PATH):
        raise HTTPException(
            status_code=503,
            detail="Database file not found"
        )

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.cursor()
        cursor.execute(query)
        return [dict(row) for row in cursor.fetchall()]

    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail=str(error))

    finally:
        connection.close()


def get_occupancy_data():
    rows = fetch_data("""
        SELECT * FROM table_current_status
        ORDER BY table_id
    """)

    for row in rows:
        row["tracking_ids"] = (
            json.loads(row["tracking_ids"])
            if row["tracking_ids"] else []
        )

    return rows


class ConnectionManager:

    def __init__(self):
        self.active_connections = []

    async def connect(self, websocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message):
        disconnected = []

        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)

        for connection in disconnected:
            self.disconnect(connection)


manager = ConnectionManager()
watcher_task = None


@app.on_event("startup")
async def startup_event():
    global watcher_task
    watcher_task = asyncio.create_task(occupancy_watcher())


@app.on_event("shutdown")
async def shutdown_event():
    global watcher_task

    if watcher_task:
        watcher_task.cancel()
        try:
            await watcher_task
        except asyncio.CancelledError:
            pass


async def occupancy_watcher():
    previous_data = None

    while True:
        try:
            current_data = await asyncio.to_thread(
                get_occupancy_data
            )

            current_json = json.dumps(
                current_data,
                sort_keys=True
            )

            if current_json != previous_data:
                await manager.broadcast({
                    "type": "occupancy_update",
                    "data": current_data
                })

                previous_data = current_json

        except Exception as error:
            print("Occupancy watcher error:", error)

        await asyncio.sleep(2)


@app.get("/")
def home():
    return {"message": "Restaurant Vision AI API is running"}


@app.get("/health")
def health():
    if not os.path.exists(DB_PATH):
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable"
        )

    connection = sqlite3.connect(DB_PATH)

    try:
        existing = {
            row[0] for row in connection.execute("""
                SELECT name FROM sqlite_master
                WHERE type='table'
            """).fetchall()
        }

        missing = REQUIRED_TABLES - existing

        if missing:
            raise HTTPException(
                status_code=503,
                detail=f"Missing database tables: {sorted(missing)}"
            )

        connection.execute("SELECT 1")

    except sqlite3.Error as error:
        raise HTTPException(status_code=503, detail=str(error))

    finally:
        connection.close()

    return {
        "status": "healthy",
        "database": DB_PATH,
        "websocket": "/ws/occupancy"
    }


@app.get("/tables")
def get_tables():
    return fetch_data("""
        SELECT * FROM table_summary
        ORDER BY table_id
    """)


@app.get("/occupancy")
def get_occupancy():
    return get_occupancy_data()


@app.get("/events")
def get_events():
    return fetch_data("""
        SELECT * FROM occupancy_events
        ORDER BY frame
    """)


@app.get("/sessions")
def get_sessions():
    return fetch_data("""
        SELECT * FROM seating_sessions
        ORDER BY table_id, start_frame
    """)


@app.websocket("/ws/occupancy")
async def occupancy_websocket(websocket: WebSocket):

    await manager.connect(websocket)

    try:
        # Send current occupancy immediately on connection
        current_data = await asyncio.to_thread(
            get_occupancy_data
        )

        await websocket.send_json({
            "type": "occupancy_update",
            "data": current_data
        })

        # Keep connection open
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        manager.disconnect(websocket)

    except Exception:
        manager.disconnect(websocket)
