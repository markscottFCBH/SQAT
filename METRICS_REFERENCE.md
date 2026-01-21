Sound Quality Assessment Tool v1 - Metrics Reference

This document explains each metric, its meaning, and the thresholds that map
to GREEN / YELLOW / RED. The source of truth is `quality_thresholds.yml`. If
that file changes, update this document to match.

How to read thresholds:
- in_range: green/yellow ranges are inclusive. Red means below red_max.
- higher_is_better: green/yellow use minimums, red is below red_max when set.
- lower_is_better: green/yellow use maximums, red is above red_min when set.

Family Rollup (overall scoring)
- Method: weighted
- Green min: 0.85
- Yellow min: 0.65
- Family weights:
  - amplitude: 0.30
  - noise: 0.30
  - reverb: 0.25
  - mic_drive: 0.10
  - speech_clarity: 0.03
  - frequency: 0.02
- Priority families: amplitude, noise, reverb
- Priority metrics: muffled_ratio (yellow_if_red)

Amplitude Metrics
- loudness_lufs (Loudness - Integrated LUFS, unit: LUFS, in_range)
  - GREEN: -32.0 to -18.0
  - YELLOW: -40.0 to -32.0 (quiet), -18.0 to -16.0 (loud)
  - RED: <= -40.0 (very quiet), >= -16.0 (too loud)
  - Meaning: Overall average loudness of the file.
- peak_dbfs (Peak Level, unit: dBFS, lower_is_better)
  - GREEN: <= 0.0
  - YELLOW: <= 0.0
  - RED: >= 0.1
  - Meaning: Maximum sample peak (risk of clipping if above 0 dBFS).
- true_peak_dbfs (True Peak Level, unit: dBFS, lower_is_better)
  - GREEN: <= 0.0
  - YELLOW: <= 1.5
  - RED: >= 1.5
  - Meaning: Inter-sample peak estimate (playback clipping risk).
- clipping_pct (Clipping Rate, unit: percent, lower_is_better)
  - GREEN: <= 0.01
  - YELLOW: <= 0.05
  - RED: >= 0.05
  - Meaning: Percent of clipped samples.

Noise Metrics
- snr_db (SNR, unit: dB, higher_is_better)
  - GREEN: >= 3.0
  - YELLOW: >= 2.0
  - RED: <= 2.0
  - Meaning: Speech-to-noise ratio; lower values mean noise is closer to speech.
- stationary_noise_db (Stationary Noise Level, unit: dBFS, lower_is_better)
  - GREEN: <= -60.0
  - YELLOW: <= -50.0
  - RED: >= -50.0
  - Meaning: Steady background noise floor.
- hum_ratio (Hum Ratio 50/60 Hz, unit: ratio, lower_is_better)
  - GREEN: <= 0.10
  - YELLOW: <= 0.45
  - RED: >= 0.45
  - Meaning: Power-line hum energy relative to total energy.
- plosive_event_count (Plosive Pops, unit: events, lower_is_better)
  - GREEN: <= 0
  - YELLOW: <= 9999
  - RED: >= 10000
  - Meaning: Count of detected plosive events (low-frequency mouth pops).
- plosive_event_rate_per_min (Plosive Rate, unit: events/min, lower_is_better)
  - GREEN: <= 0
  - YELLOW: <= 6
  - RED: >= 6
  - Meaning: Event count normalized by duration.

Reverb Metrics
- reverb_rt60_s (Reverb RT60, unit: seconds, lower_is_better)
  - GREEN: <= 100.0
  - YELLOW: not defined
  - RED: not defined
  - Meaning: Reverberation time estimate (longer is more echo).
- reverb_ratio (Reverb Ratio, unit: ratio, lower_is_better)
  - GREEN: <= 0.25
  - YELLOW: <= 0.35
  - RED: >= 0.35
  - Meaning: Reverb energy ratio (higher means more echo).

Speech Clarity Metrics
- speech_clarity_raw (Speech Clarity - Composite, unit: score, higher_is_better)
  - GREEN: >= 0.35
  - YELLOW: >= 0.00
  - RED: not defined
  - Meaning: Composite clarity score for speech.
- speech_band_ratio (Speech Band Energy Ratio, unit: ratio, higher_is_better)
  - GREEN: >= 0.35
  - YELLOW: >= 0.00
  - RED: not defined
  - Meaning: Energy in speech bands vs total.
- presence_ratio (Presence Ratio, unit: ratio, higher_is_better)
  - GREEN: >= 0.10
  - YELLOW: >= 0.00
  - RED: not defined
  - Meaning: Presence band energy relative to lower bands.
- spectral_tilt (Spectral Tilt - Speech Band, unit: score, higher_is_better)
  - GREEN: >= 0.50
  - YELLOW: >= 0.00
  - RED: not defined
  - Meaning: Brightness/tilt of speech band.
- modulation_depth (Speech Modulation Depth, unit: score, higher_is_better)
  - GREEN: >= 0.40
  - YELLOW: >= 0.00
  - RED: not defined
  - Meaning: Speech dynamics/variation.

Frequency Metrics
- high_cutoff_hz (High Frequency Extension, unit: Hz, higher_is_better)
  - GREEN: >= 9000
  - YELLOW: >= 5000
  - RED: <= 5000
  - Meaning: Highest usable frequency (roll-off indicates dull sound).
- low_cutoff_hz (Low Frequency Extension, unit: Hz, lower_is_better)
  - GREEN: <= 220
  - YELLOW: <= 300
  - RED: >= 300
  - Meaning: Lowest usable frequency (high cutoff indicates thin sound).
- muffled_ratio (Muffled Ratio, unit: ratio, higher_is_better)
  - GREEN: >= 0.01
  - YELLOW: >= 0.005
  - RED: <= 0.005
  - Meaning: Mid/high speech energy vs low/mid energy (low values sound muffled).
- sibilance_ratio (Sibilance Ratio, unit: ratio, lower_is_better)
  - GREEN: <= 0.70
  - YELLOW: <= 0.90
  - RED: >= 0.90
  - Meaning: High-frequency emphasis (excess sounds sharp).

Mic Drive Metrics
- mic_drive_harshness (Mic Drive and Harshness, unit: derived)
  - Based on RMS percentiles:
    - RED if any: rms_p50_dbfs > -17.0 or rms_p90_dbfs > -13.0
    - YELLOW if any: rms_p50_dbfs > -20.0 or rms_p90_dbfs > -16.0
    - GREEN if all: rms_p50_dbfs <= -20.0 and rms_p90_dbfs <= -16.0
  - Meaning: Detects overdriven or harsh mic levels even without clipping.

How Metrics Are Computed (implementation overview)
Notes:
- Computation details live in `audio_analysis/*.py`. This section summarizes the
  current implementation so the thresholds are interpretable.
- Signal processing uses NumPy and SciPy (FFT, filters, and resampling).

Amplitude
- loudness_lufs: simplified LUFS using a K-weighting approximation:
  a 2nd order high-pass at 1500 Hz, scaled and mixed with the original signal.
  Uses 400 ms windows with 100 ms hop, discards the lowest 10% and highest 5%
  energy windows, then converts mean-square to LUFS (with a -0.691 offset).
- rms_dbfs: sqrt(mean(x^2)) then 20*log10 with a floor to avoid -inf.
- peak_dbfs: max(abs(x)) to dBFS.
- true_peak_dbfs: upsample via `resample_poly` (4x default) then max(abs).
- clipping_pct: fraction of samples above abs(x) > 0.95.
- rms_p10/p50/p90: computed from 400 ms windowed RMS values.

Noise
- snr_db: 0.5 s window power; noise = 25th percentile, signal = median.
- stationary_noise_db: spectrogram bins with very low variance are averaged.
- noise_spectrum_score: Welch PSD slope in the 200-2000 Hz band.
- impulse_noise_score: detects large sample-to-sample spikes (5-sigma rule).
- hum_ratio: Welch PSD in 20-300 Hz, strongest harmonic near 50/60 Hz divided
  by the low-band median; optional persistence check across spectrogram frames.
- plosive_pop_count / rate: downsample to 16 kHz; 20 ms frames with 10 ms hop;
  look for short low-frequency bursts using low/mid/broad band ratios, attack
  strength, and duration/gap rules.

Reverb
- reverb_ratio: downsample to 8 kHz, bandpass 200-4000 Hz, compute segment
  autocorrelation, and estimate echo energy (10-500 ms) vs direct energy.
- reverb_rt60_s: Schroeder integration on energy decay (fallback to envelope
  slope). Uses multiple segments when possible; optional and slower.

Speech Clarity
- VAD (optional): frame-level energy in speech band plus a zero-crossing check.
- speech_band_ratio: energy in 300-3400 Hz vs 80-8000 Hz.
- presence_ratio: 4-8 kHz energy vs speech-band energy (normalized to target).
- spectral_tilt: slope of log-magnitude spectrum in 300-6000 Hz.
- modulation_depth: Hilbert envelope on speech-band signal, (P90-P10)/P90.
- composite: average of consonant/vowel ratio, spectral flatness, and formant
  peak count (Savitzky-Golay peak picking).

Frequency
- PSD via Welch; low/high cutoff are -3 dB points vs reference bands.
- muffled_ratio: 2-6 kHz energy / 300-1200 Hz energy.
- sibilance_ratio: 5-10 kHz energy / 1-4 kHz energy.

Messages
- Per-metric messages (yellow/red) are stored in `quality_thresholds.yml` and
  shown in the UI and logs.
- LUFS messages support `low:` and `high:` variants to distinguish quiet vs loud.
- Family-level messages (yellow/red) are also stored in the same file.

Change Log
- 2026-01-15: Added metric computation details and algorithm notes.
