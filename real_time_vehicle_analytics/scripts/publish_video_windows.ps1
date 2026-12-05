param([Parameter(Mandatory=$true)][string]$VideoPath,[string]$RtspUrl="rtsp://127.0.0.1:8554/traffic")
if (!(Test-Path $VideoPath)) { throw "Video not found: $VideoPath" }
# Start MediaMTX before running this script.
ffmpeg -re -stream_loop -1 -i "$VideoPath" -an -c:v libx264 -preset veryfast -tune zerolatency -pix_fmt yuv420p -f rtsp -rtsp_transport tcp "$RtspUrl"
