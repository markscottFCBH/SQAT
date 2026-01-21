# Docker Setup for Sound Quality Assessment Tool v1

This guide explains how to run the Sound Quality Assessment Tool v1 in a Docker container.

## Prerequisites

- Docker installed and running
- Docker Compose (optional, but recommended)

## Quick Start

### Option 1: Using Docker Compose (Recommended)

1. **Build and run the container:**
   ```bash
   docker-compose up --build
   ```

2. **Access the services:**
   - **API Server & Web Interface**: http://localhost:5000
     - Upload files via the web interface
     - Use REST API endpoints for programmatic access
   - **GUI Application (VNC)**: Connect to `localhost:5900` using a VNC viewer
     - For Windows/Mac: Use VNC mode (default)
     - For Linux: Can use X11 forwarding (modify docker-compose.yml)

3. **For Linux with X11 forwarding:**
   - Edit `docker-compose.yml` to use X11 mode
   - Make sure X11 forwarding is enabled
   - The container will use your host's display

### Option 2: Using Docker directly

1. **Build the image:**
   ```bash
   docker build -t sound-quality-assessment-tool:latest .
   ```

2. **Run the container:**

   **Linux (with X11):**
   ```bash
   docker run -it --rm \
     -e DISPLAY=$DISPLAY \
     -v /tmp/.X11-unix:/tmp/.X11-unix:rw \
     -v $(pwd)/audio_files:/app/audio_files:ro \
     -v $(pwd)/output:/app/output \
     -v $(pwd)/quality_thresholds.yml:/app/quality_thresholds.yml:ro \
     --network host \
     sound-quality-assessment-tool:latest
   ```

   **Windows/Mac (with VNC):**
   ```bash
   docker run -it --rm \
     -p 5900:5900 \
     -v %cd%/audio_files:/app/audio_files:ro \
     -v %cd%/output:/app/output \
     -v %cd%/quality_thresholds.yml:/app/quality_thresholds.yml:ro \
     sound-quality-assessment-tool:latest vnc
   ```
   Then connect to `localhost:5900` using a VNC viewer.

## Directory Structure

Create these directories in the `audio_qa` folder:

- `audio_files/` - Place your audio files here (mounted as read-only)
- `output/` - Analysis results will be saved here
- `quality_thresholds.yml` - Thresholds configuration file (mounted into the container)

## Usage

### Method 1: Web Interface (Recommended for file uploads)

1. **Access the web interface**: Open http://localhost:5000 in your browser

2. **Upload files**:
   - Drag and drop audio files or click to browse
   - Configure analysis settings (optional)
   - Click "Upload & Process"
   - View results in the browser

### Method 2: REST API

**Upload a single file:**
```bash
curl -X POST http://localhost:5000/api/upload \
  -F "file=@your_audio.wav"
```

**Upload multiple files:**
```bash
curl -X POST http://localhost:5000/api/upload-batch \
  -F "files=@file1.wav" \
  -F "files=@file2.wav"
```

**Process a folder:**
```bash
curl -X POST http://localhost:5000/api/process-folder \
  -H "Content-Type: application/json" \
  -d '{"folder_path": "/app/audio_files", "config": {"thresholds_yaml_path": "/app/quality_thresholds.yml"}}'
```

**List results:**
```bash
curl http://localhost:5000/api/results
```

### Method 3: GUI Application

1. **Connect via VNC**: Use a VNC viewer to connect to `localhost:5900`

2. **Use the GUI** to:
   - Browse to `/app/audio_files` in the application
   - Configure quality metrics
   - Start analysis
   - View results

### Method 4: Mounted Folders

1. **Place audio files** in the `audio_files/` directory (or mount your own directory)

2. **Access via API or GUI** to process files in the mounted folder

## Troubleshooting

### GUI Not Displaying (Linux)

- Make sure X11 forwarding is enabled: `xhost +local:docker`
- Check DISPLAY variable: `echo $DISPLAY`
- Try: `export DISPLAY=:0`

### Permission Issues

- On Linux, you may need to run: `xhost +local:docker`
- Check file permissions on mounted volumes

### VNC Connection Issues

- Make sure port 5900 is not in use
- Use a VNC viewer like:
  - Windows: TightVNC, RealVNC
  - Mac: Built-in Screen Sharing
  - Linux: Remmina, TigerVNC

### Audio Processing Errors

- Ensure audio files are in supported formats (WAV, MP3, FLAC, AAC, OGG, M4A)
- Check that files are readable and not corrupted

## Building for Production

For a production setup, you might want to:

1. Use a multi-stage build to reduce image size
2. Add health checks
3. Set up proper logging
4. Configure resource limits in docker-compose.yml

## API Endpoints

- `GET /` - Web interface for file uploads
- `GET /api/health` - Health check endpoint
- `POST /api/upload` - Upload and process a single file
- `POST /api/upload-batch` - Upload and process multiple files
- `POST /api/process-folder` - Process all files in a folder
- `GET /api/results` - List all result files
- `GET /api/results/<filename>` - Get a specific result file

## Notes

- The container includes all dependencies including PyTorch (CPU version)
- **API Server** runs on port 5000 and is accessible without VNC
- **Web Interface** provides an easy way to upload and process files
- Audio files can be uploaded via API or placed in mounted volumes
- Results are saved to `/app/output` directory (mounted as `./output`)
- The GUI requires X11 forwarding (Linux) or VNC (Windows/Mac)
- Both API server and GUI run simultaneously in the container
- Do not bake `quality_thresholds.yml` into the image; mount it and reference with `thresholds_yaml_path` in API calls if needed
