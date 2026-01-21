#!/usr/bin/env python3
"""
Validation script for YAML thresholds and RYG ratings.
"""

import argparse
import os

import numpy as np
import torch
import torchaudio
import librosa

from audio_analysis.analysis_pipeline import AnalysisPipeline
from audio_analysis.rating_engine import load_thresholds, evaluate_metrics


DEFAULT_CONFIG = {
    'amplitude': {
        'enabled': True,
        'min_db': -60,
        'max_db': -3,
        'target_lufs': -23
    },
    'reverb': {
        'enabled': True,
        'rt60_threshold': 1.0,
        'rt60_analysis': True,
        'reverb_ratio_analysis': True,
        'spectral_clarity_analysis': True
    },
    'frequency': {
        'enabled': True,
        'low_cutoff': 80,
        'high_cutoff': 15000
    },
    'noise': {
        'enabled': True,
        'snr_threshold': 20
    },
    'clarity': {
        'enabled': True
    }
}


def resolve_thresholds_path(path):
    if os.path.isabs(path):
        return path
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    return os.path.abspath(os.path.join(base_dir, path))


def format_value(value, unit):
    if value is None:
        return ""
    if unit == "Hz":
        return f"{value:.0f}"
    if unit == "%":
        return f"{value:.2f}"
    if isinstance(value, (int, float, np.floating)):
        return f"{value:.2f}"
    return str(value)


def load_audio(file_path):
    try:
        waveform, sample_rate = torchaudio.load(file_path)
        if waveform.shape[0] > 1:
            waveform = torch.mean(waveform, dim=0, keepdim=True)
        return waveform.numpy().squeeze(), sample_rate
    except Exception:
        audio_data, sample_rate = librosa.load(file_path, sr=None, mono=True)
        return audio_data, sample_rate


def main():
    parser = argparse.ArgumentParser(description="Validate RYG ratings on a WAV file.")
    parser.add_argument("file_path", help="Path to audio file")
    parser.add_argument(
        "--thresholds",
        default="quality_thresholds.yml",
        help="Path to thresholds YAML (default: quality_thresholds.yml)"
    )
    args = parser.parse_args()

    thresholds_path = resolve_thresholds_path(args.thresholds)
    thresholds = load_thresholds(thresholds_path)

    audio_data, sample_rate = load_audio(args.file_path)

    pipeline = AnalysisPipeline(
        DEFAULT_CONFIG,
        logger=_NullLogger(),
        include_none_measurements=True,
        thresholds=thresholds,
    )
    results = pipeline.analyze(audio_data, sample_rate)

    rating = evaluate_metrics(thresholds, results.get("measurements", {}))
    if results.get("legacy_overall_confidence") is not None:
        rating.legacy_overall_score = results["legacy_overall_confidence"]

    print("QUALITY METRICS (RYG):")
    print("-" * 50)
    metric_order = list((thresholds.get('metrics') or {}).keys())
    for key in metric_order:
        metric_rating = rating.per_metric.get(key)
        if not metric_rating:
            continue
        unit = thresholds.get('metrics', {}).get(key, {}).get('unit', '')
        value_text = format_value(metric_rating.value, unit)
        if value_text:
            value_part = f"{value_text} {unit}".strip()
            line = f"{metric_rating.label}: {value_part} -> {metric_rating.color.upper()}"
        else:
            line = f"{metric_rating.label}: -> {metric_rating.color.upper()}"
        if metric_rating.color in ("yellow", "red") and metric_rating.reason:
            line = f"{line} ({metric_rating.reason})"
        print(line)

    print("")
    print("OVERALL:")
    print(f"{rating.overall_color.upper()} ({rating.overall_reason})")
    print(f"Acceptable: {rating.acceptable}")
    if rating.legacy_overall_score is not None:
        print(f"Legacy Overall Confidence: {rating.legacy_overall_score:.3f}")


class _NullLogger:
    """Minimal logger to satisfy analyzer dependencies."""

    def debug(self, message):
        pass

    def info(self, message):
        pass

    def warning(self, message):
        pass

    def error(self, message):
        pass


if __name__ == "__main__":
    main()
