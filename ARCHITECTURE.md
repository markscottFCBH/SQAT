# Sound Quality Assessment Tool v1 - Architecture

## Project Layout

```
main.py
main_window.py
api_server.py
audio_analysis/
  analysis_pipeline.py
  processor.py
  rating_engine.py
  amplitude_analyzer.py
  frequency_analyzer.py
  noise_analyzer.py
  reverb_analyzer.py
  speech_clarity_analyzer.py
  lufs_reference.py
utils/
  logger.py
  headless_logger.py
quality_thresholds.yml
requirements.txt
run.bat / run.sh
setup.bat / setup.sh
```

## Architecture Overview

### Entry Points
- `main.py`: Desktop UI entry point.
- `api_server.py`: API entry point for Docker and integrations.

### UI Layer
`main_window.py` drives:
- File and folder selection.
- Per-family analysis toggles with per-metric expansion.
- Results cards and the Detail tab grouped by family.
- Thresholds editor backed by `quality_thresholds.yml`.

### Analysis Pipeline
`analysis_pipeline.py` and `processor.py`:
- Load audio.
- Build analysis segments.
- Dispatch to analyzers.
- Return metric outputs for rating.

### Analyzers (audio_analysis/)
- `amplitude_analyzer.py`: RMS, LUFS, peaks, clipping.
- `noise_analyzer.py`: SNR, stationary noise, hum, impulse, plosive pops.
- `reverb_analyzer.py`: Reverb ratio (fast) and optional RT60 (slow).
- `frequency_analyzer.py`: Frequency cutoffs, muffled ratio, sibilance ratio.
- `speech_clarity_analyzer.py`: Speech clarity metrics.

### Rating and Rollup
`rating_engine.py`:
- Applies per-metric thresholds and messages from `quality_thresholds.yml`.
- Builds family ratings (Amplitude, Noise, Reverb, Speech, Frequency, Mic Drive).
- Computes overall rating using weighted rollup plus priority overrides
  (for critical issues like loudness, reverb, noise, hum, plosives).

### Configuration
`quality_thresholds.yml` is the single source of truth for:
- Metric thresholds (green/yellow/red).
- Family weights and priority override rules.
- User-facing messages for yellow/red results.
- Optional normalized-noise pass for low LUFS recordings.

Runtime config keys (from UI or API):
- `thresholds_yaml_path`: override the thresholds file location.
- `confidence_threshold`: legacy score threshold used by the legacy pass/fail.
- `normalized_noise_lufs_threshold`: LUFS cutoff that triggers the optional
  normalized-noise re-check.

### Logging
`utils/logger.py` and `utils/headless_logger.py` provide:
- UI log streaming for desktop.
- Console logs for API/headless runs.

## Performance Notes
- RT60 is slow and should remain optional.
- Reverb ratio provides a faster reverb signal.
- Normalized-noise pass (if enabled) adds a second noise analysis step.

## Extension Points
- Add a new analyzer module under `audio_analysis/`.
- Register it in `processor.py` and `rating_engine.py`.
- Define thresholds and messages in `quality_thresholds.yml`.
