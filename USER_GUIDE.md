# Sound Quality Assessment Tool v1 - User Guide

## Overview

The Sound Quality Assessment Tool v1 is a desktop and API-capable tool that evaluates speech recordings for common quality issues. It checks multiple metrics, groups them into families, and assigns Green/Yellow/Red ratings to help reviewers and self-recordists quickly understand problems and fixes.

Key goals:
- Catch obvious recording issues early (low volume, heavy reverb, hum, plosives, harshness).
- Provide clear, simple guidance for non-technical users.
- Support batch processing and API integration.

## Quick Start (Desktop)

1. Run the app:
   - Windows: `run.bat`
   - macOS/Linux: `run.sh`
   - Or: `python main.py`
2. Drag files into the main panel or use Select Files/Select Folder.
3. Choose which analysis families to run (expand a family to enable/disable its metrics).
4. Click Start Analysis.
5. Review Results, open Detail for any file, and export a report if needed.

## Supported Audio Formats

- WAV, MP3, FLAC, AAC, OGG, M4A, Opus

## Interface Guide

### Main tab
- File area: drag/drop or browse for files.
- Analysis Options: toggle families and individual metrics.
- Results: shows per-file summary cards and family ratings.

### Detail tab
- Per-file metric table grouped by family.
- Each row shows metric value, rating, and user-friendly message.
- Export button saves a CSV report for the current session.

### Thresholds tab
- Edit metric thresholds and messages.
- Changes are saved to `quality_thresholds.yml`.

## Typical Workflow

1. Load files or a folder.
2. Confirm analysis families and slow options (RT60) as needed.
3. Run analysis.
4. Review file cards and family summaries.
5. Open Detail for any file needing review.
6. Export the session report (CSV) if you need to share or integrate results.

## Ratings and Rollup Logic

### Metric Ratings
Each metric is rated Green, Yellow, or Red based on thresholds in `quality_thresholds.yml`.

### Family Ratings
Metrics are grouped into families (Amplitude, Noise, Reverb, Speech Clarity, Frequency, Mic Drive). Family color is computed using the rollup method configured in `quality_thresholds.yml`:
- Counts method (if enabled): red/yellow based on how many metrics failed.
- Weighted method (current): metrics are weighted and converted to a score.

### Overall Rating
Overall rating is computed from family scores using family weights. Priority overrides can force overall Yellow/Red if certain metrics are Yellow/Red.

## Metrics and Families

### Amplitude Family
Focus: recording level and clipping.
- Loudness (Integrated LUFS): overall perceived volume.
- Peak Level: highest sample peak.
- True Peak Level: overs that may clip on playback.
- Clipping Rate: percentage of clipped samples.

### Noise Family
Focus: background noise and artifacts.
- SNR: signal-to-noise ratio.
- Stationary Noise Level: steady background noise.
- Hum Ratio (50/60 Hz): power-line hum energy.
- Plosive Pops: number of detected mouth/air bursts.
- Plosive Rate: plosive count per minute.

### Reverb Family
Focus: room echo and distance.
- Reverb Ratio: direct vs. reflected energy.
- RT60 (optional, slow): decay time for reflections.

### Speech Clarity Family
Focus: speech intelligibility factors.
- Speech Clarity (Composite)
- Speech Band Energy Ratio
- Presence Ratio
- Spectral Tilt (Speech Band)
- Speech Modulation Depth

### Frequency Family
Focus: bandwidth and tone balance.
- High Frequency Extension
- Low Frequency Extension
- Muffled Ratio (2-6 kHz vs. 300-1200 Hz)
- Sibilance Ratio (5-10 kHz vs. 1-4 kHz)

### Mic Drive Family
Focus: harshness and overload that may happen before clipping.
- Mic Drive & Harshness

## Thresholds and Messages

All thresholds and user messages live in `quality_thresholds.yml`.

- Each metric has Green/Yellow/Red thresholds.
- Yellow/Red messages are shown in the Detail tab and the processing log.
- The Thresholds tab lets you edit values and messages without editing files by hand.
- For LUFS, you can provide different messages for quiet vs. loud values using:
  - `low:` for too quiet
  - `high:` for too loud
  In the Thresholds tab, enter these on separate lines (e.g., `low: ...`, `high: ...`).

Current LUFS ranges (default):
- Green: -32 to -18 LUFS
- Yellow (quiet): -40 to -32 LUFS
- Yellow (loud): -18 to -16 LUFS
- Red (quiet): <= -40 LUFS
- Red (loud): >= -16 LUFS

Tip: Adjust thresholds gradually and re-test known-good files before applying broad changes.

## Export Report (CSV)

The Detail tab export button writes a CSV for the current session.

Columns include:
- File, Overall Rating, Overall Reason
- Row Type (family or metric)
- Family, Metric Key, Metric, Value, Unit, Rating, Message, Reason

This format is easy to consume in spreadsheets or external tools.

## Integration and Packaging

The repo is already packaged for integration work:
- Docker container support (`Dockerfile`, `docker-compose.yml`, `docker-entrypoint.sh`).
- API server (`api_server.py`) with REST endpoints.
- API usage guide (`API_USAGE.md`) and Docker instructions (`DOCKER_README.md`).

Recommended starting points:
- `DOCKER_README.md` for container usage.
- `API_USAGE.md` for API endpoints and sample requests.
- `ARCHITECTURE.md` for design overview.

## Libraries and Dependencies

Python (requirements in `requirements.txt`):
- PyTorch CPU + Torchaudio
- librosa, scipy, numpy
- PyQt5
- pandas, matplotlib, seaborn, scikit-learn
- soundfile, audioread
- joblib, PyYAML
- Flask + flask-cors + werkzeug

Docker system dependencies (in `Dockerfile`):
- ffmpeg
- libsndfile
- portaudio
- X11/VNC packages for GUI in container

## Performance Notes

- RT60 analysis is slow. Leave it off unless needed.
- Reverb Ratio and Noise analysis are faster and typically sufficient for screening.
- Long files will take longer; batch in smaller chunks if needed.

## Troubleshooting

- No files found: check format and file access permissions.
- Very slow runs: disable RT60, reduce enabled families.
- All files fail: thresholds may be too strict; verify against known-good samples.
- Export is empty: run at least one analysis session before exporting.

## Where to Change Things

- Thresholds: `quality_thresholds.yml` or Thresholds tab.
- Analysis families: Main tab toggles.
- API behavior: `api_server.py`.
- UI logic: `main_window.py`.
