# Restaurant Vision AI

Computer-vision-based restaurant table occupancy monitoring and
seating analytics prototype.

## Implemented components

- YOLO person detection and ByteTrack tracking
- Polygon-based table zones
- Temporal occupancy smoothing
- Occupancy event and seating-session analytics
- SQLite persistence
- FastAPI REST API
- WebSocket occupancy endpoint
- Streamlit analytics dashboard
- Privacy-blurred sample demo video

## Files

- `main.py`: FastAPI backend
- `dashboard.py`: Streamlit dashboard
- `table_config.json`: Table-zone configuration
- `restaurant_analytics.db`: Sample analytics database
- `evaluation_report.txt`: Notebook validation report
- `restaurant_privacy_blurred_demo.mp4`: Full-frame blurred demo
- `Dockerfile` and `docker-compose.yml`: Container setup

## Run with Docker

Install Docker Desktop, then run:

```bash
docker compose up --build
```

API: http://localhost:8001/health

Dashboard: http://localhost:8501

Stop:

```bash
docker compose down
```

The database is mounted read-only in the API container.
The API reads the saved analytics; this deployment does not run
YOLO inference or update the database from a live camera.

## Run without Docker

Install dependencies:

```bash
pip install -r requirements.txt
```

Start API:

```bash
uvicorn main:app --host 0.0.0.0 --port 8001
```

Start dashboard in another terminal:

```bash
streamlit run dashboard.py
```

## Evaluation

See `evaluation_report.txt` for the notebook's recorded checks.

## Privacy

The supplied demo uses full-frame blur. It is not selective face
anonymization. Review all media and obtain required permissions
before sharing.

## Limitations

This is a prototype evaluated on a sample video. WebSocket updates
reflect changes in the stored occupancy database. Live camera
inference, production monitoring, authentication and deployment
security require additional implementation and testing.
