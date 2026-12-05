# -Vehicle-Analytics-
Real-Time Vehicle Detection and Analytics using Python
# Real-Time Vehicle Analytics Pipeline

End-to-end internship project scaffold: MediaMTX RTSP ingestion -> NVIDIA DeepStream detection/tracking/colour classification/line crossing -> FastAPI -> PostgreSQL -> React dashboard.

## Hardware/runtime
DeepStream requires a compatible NVIDIA GPU, driver, CUDA/TensorRT and supported Linux DeepStream environment. Intel HD Graphics 5500 cannot run NVIDIA DeepStream. Keep your existing Windows MediaMTX + FFmpeg RTSP publisher; run DeepStream on a compatible NVIDIA Linux host. A free Colab T4 can be used for model experiments, but is not automatically a supported always-on DeepStream deployment host.

## Start services
Install Docker Desktop, then from the repository root:
```bash
docker compose -f infra/docker-compose.yml up --build -d
```
API: http://localhost:8000/docs ; PostgreSQL: localhost:5432 ; RTSP publish URL: rtsp://localhost:8554/traffic

Publish video (MediaMTX must be running):
```powershell
.\scripts\publish_video_windows.ps1 -VideoPath "C:\mediamtx\traffic.mp4"
```
Verify with VLC: `rtsp://127.0.0.1:8554/traffic`.

## DeepStream host
Install a compatible NVIDIA DeepStream SDK and matching `pyds` bindings. Add compatible models under `deepstream/models/` and edit the PGIE/SGIE configs to match their tensor names, labels, class IDs and preprocessing. The provided configs are templates, not pretrained weights.
```bash
export RTSP_URL=rtsp://MEDIAMTX_HOST:8554/traffic
export API_URL=http://BACKEND_HOST:8000/api/events
cd deepstream
python3 app.py
```
Set host IPs rather than localhost when services run on another machine. DeepStream elements used: `nvstreammux`, PGIE `nvinfer`, `nvtracker`, SGIE `nvinfer`, `nvdsosd`.

## Dashboard
```bash
cd frontend
npm install
npm run dev
```
Open the Vite URL (normally http://localhost:5173). It polls the API every 2.5 seconds.

## Important implementation notes
- PGIE detects vehicles; tracker supplies object IDs; SGIE classifies cropped vehicle objects.
- `app.py` counts a tracked vehicle once when its centroid crosses a vertical line at 50% frame width. Set `LINE_X_RATIO` to change it.
- The SGIE label is read from DeepStream classifier metadata. Unknown is returned if the classifier does not emit a label.
- Vehicle class IDs in `app.py` currently assume 0=car, 1=motorcycle, 2=bus, 3=truck. Update to match the detector.
- This scaffold needs real compatible detector and colour-classifier models plus validation on the target DeepStream version before it can be called fully operational.

## Assignment demo checklist
1. Introduce yourself and project goal.
2. Explain MediaMTX -> DeepStream -> PostgreSQL/API -> React.
3. Show bounding boxes, tracking IDs, SGIE colour result, crossing logic and DB insert.
4. Show RTSP stream, running inference, database rows and dashboard refresh.
