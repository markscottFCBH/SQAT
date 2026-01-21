# Integration Plan - Sound Quality Assessment Tool v1

## Purpose
Provide a handoff plan for packaging and integrating the analyzer into Docker/API workflows without baking `quality_thresholds.yml` into the image.

## Scope
- Desktop UI (local)
- API service (Docker)
- Lambda variant (optional)
- Runtime configuration and outputs

## Key Requirement (Do Not Bake Thresholds)
The thresholds file must be supplied at runtime:
- Do not bake `quality_thresholds.yml` into the Docker image.
- Mount the thresholds file from the host (or config store) into the container.
- Point `thresholds_yaml_path` at the mounted file.
- Prefer an env var (e.g., `THRESHOLDS_PATH`) so the path can be set at runtime.

## Runtime Modes
1. Desktop UI
   - Entry point: `main.py` (or `run.bat` / `run.sh`).
   - Thresholds are saved to `quality_thresholds.yml`.

2. Docker API + UI
   - Image: `Dockerfile`
   - API entry: `api_server.py` (see `API_USAGE.md`).
   - UI is available via VNC (optional).

3. Lambda (Optional)
   - Image: `Dockerfile.lambda`
   - Entry: `lambda_handler.py`
   - Use for batch/async processing only if needed.

## Configuration and Thresholds
- `quality_thresholds.yml` is the source of truth for thresholds, weights, and user messages.
- Family rollups use weighted scoring plus priority overrides for critical issues
  (loudness, reverb, noise, hum, plosives).
- RT60 is slow and should stay disabled unless explicitly enabled.
- Reverb ratio provides a fast signal for room echo.
- Normalized-noise pass can be enabled for low LUFS files and adds extra runtime.

## Example Docker Run (API)
```bash
docker run --rm -p 5000:5000 ^
  -e THRESHOLDS_PATH=/app/quality_thresholds.yml ^
  -v C:\path\to\quality_thresholds.yml:/app/quality_thresholds.yml ^
  -v C:\path\to\output:/app/output ^
  sound-quality-assessment-tool:latest
```

## Example docker-compose (API)
```yaml
services:
  sound-quality-assessment-tool:
    build: .
    ports:
      - "5000:5000"
    environment:
      THRESHOLDS_PATH: /app/quality_thresholds.yml
    volumes:
      - ./quality_thresholds.yml:/app/quality_thresholds.yml
      - ./output:/app/output
```

## API Integration
See `API_USAGE.md` for endpoints:
- `GET /api/health`
- `POST /api/upload`
- `POST /api/upload-batch`
- `POST /api/process-folder`
- `GET /api/results`
- `GET /api/results/<filename>`

## Outputs
- JSON results are written to `/app/output` in Docker.
- Logs are written to stdout (capture via Docker logs).

## Suggested Integration Steps
1. Build Docker image from `Dockerfile`.
2. Run container with mounted `quality_thresholds.yml`.
3. Validate `/api/health`.
4. Upload files via `/api/upload` or `/api/upload-batch`.
5. Collect results from `/api/results` or `/app/output`.

## Optional Enhancements (If Integration Team Wants)
- Add a config mount for other runtime overrides (confidence threshold,
  analysis toggles).
- Add a config endpoint to report the active thresholds path and version.
