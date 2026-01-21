# Sound Quality Assessment Tool v1

Python-based audio quality analyzer with a PyQt5 desktop UI and an optional REST API. It evaluates speech recordings across multiple metric families, rolls those metrics into Green/Yellow/Red ratings, and supports batch analysis with CSV export.

## What It Does

- Batch analyze audio files with per-metric and per-family ratings.
- Group results into families (Amplitude, Noise, Reverb, Speech Clarity, Frequency, Mic Drive).
- Export session results as CSV.
- Edit thresholds and messages from the UI (writes to `quality_thresholds.yml`).
- Run locally as a desktop app or headlessly via the API server.

## Supported Audio Formats

WAV, MP3, FLAC, AAC, OGG, M4A, Opus

## Requirements

- Python 3.10.10
- Pinned Python dependencies in `requirements.txt`
- System audio libraries (for local installs): ffmpeg, libsndfile, portaudio

Note: `torch==2.5.1+cpu` and `torchaudio==2.5.1+cpu` come from the PyTorch CPU index. If `pip install -r requirements.txt` fails, install them first:

```powershell
pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1+cpu torchaudio==2.5.1+cpu
```

## Quick Start (Windows)

```powershell
.\setup.bat
.\run.bat
```

## Quick Start (macOS/Linux)

```bash
./setup.sh
./run.sh
```

## Standalone Windows Build (ZIP)

Use the build script to regenerate the ZIP after code changes:

```powershell
.\build_pyinstaller.bat
```

Artifacts:
- `dist\AudioQualityAnalyzer\AudioQualityAnalyzer.exe`
- `dist\AudioQualityAnalyzer.zip`

Share the ZIP and instruct recipients to extract and run `AudioQualityAnalyzer.exe`. The bundled folder must include `quality_thresholds.yml` next to the exe.

## API Server

Run locally:

```powershell
python api_server.py
```

Or use Docker:

```bash
docker-compose up --build
```

The API listens on port 5000. See `API_USAGE.md` for endpoints and request/response examples.

## Configuration

- `quality_thresholds.yml` controls thresholds, labels, and messages.
- Use the Thresholds tab in the UI to edit values without touching the file.
- LUFS messages can be split into `low:` and `high:` variants to distinguish quiet vs loud.
- `recommended_settings.py` contains suggested settings by use case.

## Logs and Outputs

- Runtime log: `audio_qa.log`
- Exported session CSV: default name `audio_quality_report.csv` (from the Detail tab)

## Project Layout

- `main.py` - application entry point
- `main_window.py` - PyQt5 UI
- `audio_analysis/` - analysis pipeline and metrics
- `utils/` - shared helpers and logging
- `api_server.py` - REST API server

## Documentation

- `USER_GUIDE.md` - full workflow, metrics, thresholds, and configuration
- `METRICS_REFERENCE.md` - metric definitions and references
- `ARCHITECTURE.md` - system overview and data flow
- `API_USAGE.md` - API endpoints and examples
- `DOCKER_README.md` - Docker and deployment details
