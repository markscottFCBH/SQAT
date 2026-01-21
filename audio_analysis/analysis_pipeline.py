"""
Shared analysis pipeline for audio quality metrics.
"""

import os
from dataclasses import asdict
from typing import Any, Callable, Dict, Optional

import numpy as np

from .amplitude_analyzer import AmplitudeAnalyzer
from .reverb_analyzer import ReverbAnalyzer
from .frequency_analyzer import FrequencyAnalyzer
from .noise_analyzer import NoiseAnalyzer
from .speech_clarity_analyzer import SpeechClarityAnalyzer
from .rating_engine import load_thresholds, evaluate_metrics, rollup_families


class AnalysisPipeline:
    def __init__(
        self,
        config: Dict[str, Any],
        logger,
        include_none_measurements: bool = False,
        thresholds: Optional[Dict[str, Any]] = None,
    ):
        self.config = config or {}
        self.logger = logger
        self.include_none_measurements = include_none_measurements
        self.thresholds_path = self.config.get("thresholds_yaml_path", "quality_thresholds.yml")
        self.thresholds = thresholds

        if self.thresholds is None:
            try:
                resolved_path = self._resolve_thresholds_path(self.thresholds_path)
                self.thresholds = load_thresholds(resolved_path)
                self.thresholds_path = resolved_path
            except Exception as e:
                self.logger.error(f"Failed to load thresholds YAML ({self.thresholds_path}): {e}")
                self.thresholds = None

        self.analyzers = {
            "amplitude": self._init_analyzer("amplitude", AmplitudeAnalyzer, self.config.get("amplitude", {})),
            "reverb": self._init_analyzer("reverb", ReverbAnalyzer, self.config.get("reverb", {})),
            "frequency": self._init_analyzer("frequency", FrequencyAnalyzer, self.config.get("frequency", {})),
            "noise": self._init_analyzer("noise", NoiseAnalyzer, self.config.get("noise", {})),
            "clarity": self._init_analyzer("clarity", SpeechClarityAnalyzer, self.config.get("clarity", {})),
        }

    def analyze(
        self,
        audio_data: np.ndarray,
        sample_rate: int,
        filename: str = "",
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        results = {
            "filename": filename,
            "sample_rate": sample_rate,
            "duration": len(audio_data) / sample_rate,
            "amplitude_score": 0.0,
            "reverb_score": 0.0,
            "frequency_score": 0.0,
            "noise_score": 0.0,
            "overall_confidence": 0.0,
            "ratings": {},
            "overall_color": None,
            "overall_reason": None,
            "overall_acceptable": None,
            "normalized_measurements": {},
            "normalized_ratings": {},
            "normalized_overall_color": None,
            "normalized_overall_reason": None,
            "normalized_overall_acceptable": None,
        }
        measurements: Dict[str, Any] = {}
        legacy_scores = []

        stage_count = 5
        stage_index = 0

        if progress_callback:
            progress_callback(stage_index, stage_count)
        self._run_amplitude(audio_data, sample_rate, results, measurements, legacy_scores)
        stage_index += 1
        if progress_callback:
            progress_callback(stage_index, stage_count)
        self._run_reverb(audio_data, sample_rate, results, measurements, legacy_scores)
        stage_index += 1
        if progress_callback:
            progress_callback(stage_index, stage_count)
        self._run_frequency(audio_data, sample_rate, results, measurements, legacy_scores)
        stage_index += 1
        if progress_callback:
            progress_callback(stage_index, stage_count)
        self._run_noise(audio_data, sample_rate, results, measurements, legacy_scores)
        stage_index += 1
        if progress_callback:
            progress_callback(stage_index, stage_count)
        self._run_clarity(audio_data, sample_rate, results, measurements)
        stage_index += 1
        if progress_callback:
            progress_callback(stage_index, stage_count)

        enabled_metrics = self.config.get("enabled_metrics")
        if isinstance(enabled_metrics, dict) and enabled_metrics:
            for key in list(measurements.keys()):
                if key in enabled_metrics and not enabled_metrics[key]:
                    measurements.pop(key, None)

        results["measurements"] = measurements

        normalized_measurements = self._analyze_normalized(audio_data, sample_rate, measurements)
        if isinstance(enabled_metrics, dict) and enabled_metrics:
            for key in list(normalized_measurements.keys()):
                if key in enabled_metrics and not enabled_metrics[key]:
                    normalized_measurements.pop(key, None)
        results["normalized_measurements"] = normalized_measurements

        if legacy_scores:
            results["overall_confidence"] = np.mean(legacy_scores)
        else:
            self.logger.warning("No analysis modules enabled")
            results["overall_confidence"] = 0.0
        results["legacy_overall_confidence"] = results["overall_confidence"]

        enabled_tests = []
        passed_tests = []
        failed_tests = []

        if self.thresholds:
            rating_result = evaluate_metrics(self.thresholds, measurements)
            rating_result.legacy_overall_score = results["overall_confidence"]
            results["ratings"] = {key: asdict(value) for key, value in rating_result.per_metric.items()}
            results["overall_color"] = rating_result.overall_color
            results["overall_reason"] = rating_result.overall_reason
            results["overall_acceptable"] = rating_result.acceptable
            results["overall_pass"] = rating_result.acceptable

            family_ratings, family_color, family_reason = rollup_families(
                self.thresholds, rating_result.per_metric
            )
            if family_ratings:
                overall_cfg = self.thresholds.get("overall", {})
                acceptable_colors = set(overall_cfg.get("acceptable_colors", ["green"]))
                results["family_ratings"] = family_ratings
                if family_color and family_reason:
                    results["overall_color"] = family_color
                    results["overall_reason"] = family_reason
                    results["overall_acceptable"] = family_color in acceptable_colors
                    results["overall_pass"] = results["overall_acceptable"]

            for rating in rating_result.per_metric.values():
                label = rating.label or rating.key
                enabled_tests.append(label)
                if rating.color == "red":
                    failed_tests.append(label)
                else:
                    passed_tests.append(label)

            if normalized_measurements:
                normalized_rating = evaluate_metrics(self.thresholds, normalized_measurements)
                results["normalized_ratings"] = {
                    key: asdict(value) for key, value in normalized_rating.per_metric.items()
                }
                results["normalized_overall_color"] = normalized_rating.overall_color
                results["normalized_overall_reason"] = normalized_rating.overall_reason
                results["normalized_overall_acceptable"] = normalized_rating.acceptable
        else:
            confidence_threshold = self.config.get("confidence_threshold", 0.7)
            if self.config.get("amplitude", {}).get("enabled", True):
                enabled_tests.append("Amplitude")
                if results["amplitude_score"] >= confidence_threshold:
                    passed_tests.append("Amplitude")
                else:
                    failed_tests.append("Amplitude")
            if self.config.get("reverb", {}).get("enabled", True):
                enabled_tests.append("Reverb")
                if results["reverb_score"] >= confidence_threshold:
                    passed_tests.append("Reverb")
                else:
                    failed_tests.append("Reverb")
            if self.config.get("frequency", {}).get("enabled", True):
                enabled_tests.append("Frequency")
                if results["frequency_score"] >= confidence_threshold:
                    passed_tests.append("Frequency")
                else:
                    failed_tests.append("Frequency")
            if self.config.get("noise", {}).get("enabled", True):
                enabled_tests.append("Noise")
                if results["noise_score"] >= confidence_threshold:
                    passed_tests.append("Noise")
                else:
                    failed_tests.append("Noise")
            results["overall_pass"] = (len(failed_tests) == 0 and len(passed_tests) > 0)
            results["overall_acceptable"] = results["overall_pass"]

        results["enabled_tests"] = enabled_tests
        results["passed_tests"] = passed_tests
        results["failed_tests"] = failed_tests
        results["flags"] = self._detect_internal_mic_flags(measurements, results.get("ratings", {}))

        return results

    def _analyze_normalized(self, audio_data, sample_rate, measurements):
        """Analyze non-amplitude metrics on a loudness-normalized copy."""
        try:
            loudness = measurements.get("loudness_lufs")
            if loudness is None or not np.isfinite(loudness):
                return {}

            target_lufs = self.config.get("amplitude", {}).get("target_lufs", -23.0)
            if target_lufs is None or not np.isfinite(target_lufs):
                return {}

            lufs_threshold = self.config.get("normalized_noise_lufs_threshold", -32.0)
            if lufs_threshold is not None and float(loudness) >= float(lufs_threshold):
                return {}

            gain_db = float(target_lufs) - float(loudness)
            gain = 10 ** (gain_db / 20.0)
            normalized_audio = audio_data * gain
        except Exception:
            return {}

        normalized_measurements: Dict[str, Any] = {}

        if self.config.get("noise", {}).get("enabled", True) and self.analyzers.get("noise"):
            noise_results = self.analyzers["noise"].analyze(normalized_audio, sample_rate)
            if isinstance(noise_results, dict):
                self._add_measurement(normalized_measurements, "snr_db", noise_results.get("snr_db"))
                self._add_measurement(
                    normalized_measurements, "stationary_noise_db", noise_results.get("stationary_noise_db")
                )
                self._add_measurement(normalized_measurements, "noise_spectrum_score", noise_results.get("noise_spectrum_score"))
                self._add_measurement(normalized_measurements, "impulse_noise_score", noise_results.get("impulse_noise_score"))
                self._add_measurement(normalized_measurements, "hum_ratio", noise_results.get("hum_ratio"))

        return normalized_measurements

    def _init_analyzer(self, name: str, analyzer_cls, cfg: Dict[str, Any]):
        if not cfg.get("enabled", True):
            return None
        try:
            return analyzer_cls(cfg, self.logger)
        except Exception as e:
            self.logger.error(f"Failed to initialize {name} analyzer: {e}")
            return None

    def _run_amplitude(self, audio_data, sample_rate, results, measurements, legacy_scores):
        analyzer = self.analyzers.get("amplitude")
        if not analyzer:
            return
        try:
            amp_results = analyzer.analyze(audio_data, sample_rate)
            if isinstance(amp_results, dict):
                results["amplitude_score"] = amp_results.get("amplitude_score", 0.0)
                self._add_measurement(measurements, "peak_dbfs", amp_results.get("peak_dbfs"))
                self._add_measurement(measurements, "true_peak_dbfs", amp_results.get("true_peak_dbfs"))
                self._add_measurement(measurements, "rms_dbfs", amp_results.get("rms_dbfs"))
                self._add_measurement(measurements, "crest_factor_db", amp_results.get("crest_factor_db"))
                self._add_measurement(measurements, "clipping_pct", amp_results.get("clipping_pct"))
                self._add_measurement(measurements, "loudness_lufs", amp_results.get("loudness_lufs"))
                self._add_measurement(measurements, "rms_p10_dbfs", amp_results.get("rms_p10_dbfs"))
                self._add_measurement(measurements, "rms_p50_dbfs", amp_results.get("rms_p50_dbfs"))
                self._add_measurement(measurements, "rms_p90_dbfs", amp_results.get("rms_p90_dbfs"))
            else:
                results["amplitude_score"] = float(amp_results)
            legacy_scores.append(results["amplitude_score"])
        except Exception as e:
            self.logger.error(f"Amplitude analysis failed: {e}")
            results["amplitude_score"] = 0.0

    def _run_reverb(self, audio_data, sample_rate, results, measurements, legacy_scores):
        analyzer = self.analyzers.get("reverb")
        if not analyzer:
            return
        try:
            reverb_results = analyzer.analyze(audio_data, sample_rate)
            if isinstance(reverb_results, dict):
                results["reverb_score"] = reverb_results.get("overall_score", 0.0)
                results["reverb_details"] = reverb_results
                self._add_measurement(measurements, "reverb_rt60_s", reverb_results.get("reverb_rt60_s"))
                self._add_measurement(measurements, "reverb_ratio", reverb_results.get("reverb_ratio"))
            else:
                results["reverb_score"] = float(reverb_results)
                results["reverb_details"] = {
                    "overall_score": results["reverb_score"],
                    "spectral_clarity_enabled": False,
                }
            legacy_scores.append(results["reverb_score"])
        except Exception as e:
            self.logger.error(f"Reverb analysis failed: {e}")
            results["reverb_score"] = 0.0
            results["reverb_details"] = {"overall_score": 0.0, "spectral_clarity_enabled": False}

    def _run_frequency(self, audio_data, sample_rate, results, measurements, legacy_scores):
        analyzer = self.analyzers.get("frequency")
        if not analyzer:
            return
        try:
            frequency_results = analyzer.analyze(audio_data, sample_rate)
            if isinstance(frequency_results, dict):
                results["frequency_score"] = frequency_results.get("frequency_score", 0.0)
                self._add_measurement(measurements, "low_cutoff_hz", frequency_results.get("low_cutoff_hz"))
                self._add_measurement(measurements, "high_cutoff_hz", frequency_results.get("high_cutoff_hz"))
                self._add_measurement(measurements, "muffled_ratio", frequency_results.get("muffled_ratio"))
                self._add_measurement(measurements, "sibilance_ratio", frequency_results.get("sibilance_ratio"))
            else:
                results["frequency_score"] = float(frequency_results)
            legacy_scores.append(results["frequency_score"])
        except Exception as e:
            self.logger.error(f"Frequency analysis failed: {e}")
            results["frequency_score"] = 0.0

    def _run_noise(self, audio_data, sample_rate, results, measurements, legacy_scores):
        analyzer = self.analyzers.get("noise")
        if not analyzer:
            return
        try:
            noise_results = analyzer.analyze(audio_data, sample_rate)
            if isinstance(noise_results, dict):
                results["noise_score"] = noise_results.get("noise_score", 0.0)
                self._add_measurement(measurements, "snr_db", noise_results.get("snr_db"))
                self._add_measurement(measurements, "stationary_noise_db", noise_results.get("stationary_noise_db"))
                self._add_measurement(measurements, "noise_spectrum_score", noise_results.get("noise_spectrum_score"))
                self._add_measurement(measurements, "impulse_noise_score", noise_results.get("impulse_noise_score"))
                self._add_measurement(measurements, "hum_ratio", noise_results.get("hum_ratio"))
                self._add_measurement(
                    measurements, "plosive_event_count", noise_results.get("plosive_event_count")
                )
                self._add_measurement(
                    measurements, "plosive_event_rate_per_min", noise_results.get("plosive_event_rate_per_min")
                )
            else:
                results["noise_score"] = float(noise_results)
            legacy_scores.append(results["noise_score"])
        except Exception as e:
            self.logger.error(f"Noise analysis failed: {e}")
            results["noise_score"] = 0.0

    def _run_clarity(self, audio_data, sample_rate, results, measurements):
        analyzer = self.analyzers.get("clarity")
        if not analyzer:
            return
        try:
            clarity_results = analyzer.analyze(audio_data, sample_rate)
            if isinstance(clarity_results, dict):
                self._add_measurement(measurements, "speech_clarity_raw", clarity_results.get("speech_clarity_raw"))
                self._add_measurement(measurements, "speech_band_ratio", clarity_results.get("speech_band_ratio"))
                self._add_measurement(measurements, "presence_ratio", clarity_results.get("presence_ratio"))
                self._add_measurement(measurements, "spectral_tilt", clarity_results.get("spectral_tilt"))
                self._add_measurement(measurements, "modulation_depth", clarity_results.get("modulation_depth"))
        except Exception as e:
            self.logger.error(f"Speech clarity analysis failed: {e}")

    def _detect_internal_mic_flags(self, measurements: Dict[str, Any], ratings: Dict[str, Any]):
        config = self.config.get("internal_mic", {})
        if not config.get("enabled", True):
            return []

        reverb_ratio = measurements.get("reverb_ratio")
        peak_dbfs = measurements.get("peak_dbfs")
        clipping_pct = measurements.get("clipping_pct")
        harshness = ratings.get("mic_drive_harshness", {})
        harshness_color = harshness.get("color") if isinstance(harshness, dict) else None

        reverb_min = float(config.get("reverb_ratio_min", 0.4))
        peak_min = float(config.get("peak_dbfs_min", 0.1))
        clipping_min = float(config.get("clipping_pct_min", 0.01))
        harshness_colors = set(config.get("harshness_colors", ["yellow", "red"]))

        if reverb_ratio is None or reverb_ratio < reverb_min:
            return []

        if peak_dbfs is not None and peak_dbfs >= peak_min:
            return ["Possible Internal Mic"]
        if clipping_pct is not None and clipping_pct >= clipping_min:
            return ["Possible Internal Mic"]
        if harshness_color in harshness_colors:
            return ["Possible Internal Mic"]

        return []

    def _add_measurement(self, measurements: Dict[str, Any], key: str, value: Any) -> None:
        if value is None and not self.include_none_measurements:
            return
        measurements[key] = value

    def _resolve_thresholds_path(self, path: str) -> str:
        if os.path.isabs(path):
            return path
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        return os.path.abspath(os.path.join(base_dir, path))
