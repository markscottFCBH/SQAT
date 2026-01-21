"""
Speech clarity analyzer for articulation and presence.
"""

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import scipy.signal


class SpeechClarityAnalyzer:
    def __init__(self, config: Dict[str, Any], logger):
        self.config = config or {}
        self.logger = logger

    def analyze(self, audio_data: np.ndarray, sample_rate: int) -> Dict[str, Any]:
        try:
            if len(audio_data) < 1024 or sample_rate <= 0:
                return self._empty_results()

            segments = self._sample_segments(audio_data, sample_rate)
            if not segments:
                return self._empty_results()

            speech_band_low, speech_band_high = self._speech_band(sample_rate)
            presence_low, presence_high = self._presence_band(sample_rate)
            tilt_low, tilt_high = self._tilt_band(sample_rate)

            bandpass_sos = self._bandpass_sos(sample_rate, speech_band_low, speech_band_high)

            speech_band_ratios: List[float] = []
            presence_ratios: List[float] = []
            spectral_tilts: List[float] = []
            modulation_depths: List[float] = []
            clarity_scores: List[float] = []

            for segment in segments:
                if len(segment) < 1024:
                    continue

                freqs, magnitude, speech_audio = self._speech_spectrum(
                    segment,
                    sample_rate,
                    speech_band_low,
                    speech_band_high,
                )
                if magnitude is None:
                    continue
                power = magnitude ** 2

                speech_ratio = self._band_ratio(
                    power, freqs, speech_band_low, speech_band_high, 80.0, min(8000.0, sample_rate * 0.45)
                )
                if speech_ratio is not None:
                    speech_band_ratios.append(speech_ratio)

                presence_ratio = self._presence_ratio(
                    power, freqs, speech_band_low, speech_band_high, presence_low, presence_high
                )
                if presence_ratio is not None:
                    presence_ratios.append(presence_ratio)

                tilt_score = self._spectral_tilt_score(magnitude, freqs, tilt_low, tilt_high)
                if tilt_score is not None:
                    spectral_tilts.append(tilt_score)

                clarity_score = self._spectral_clarity_score(magnitude, freqs)
                if clarity_score is not None:
                    clarity_scores.append(clarity_score)

                depth_score = self._modulation_depth(
                    speech_audio if speech_audio is not None else segment,
                    sample_rate,
                    bandpass_sos,
                )
                if depth_score is not None:
                    modulation_depths.append(depth_score)

            results = self._empty_results()
            results["speech_band_ratio"] = self._mean_or_none(speech_band_ratios)
            results["presence_ratio"] = self._mean_or_none(presence_ratios)
            results["spectral_tilt"] = self._mean_or_none(spectral_tilts)
            results["modulation_depth"] = self._mean_or_none(modulation_depths)
            results["speech_clarity_raw"] = self._finalize_clarity_score(clarity_scores)

            return results

        except Exception as e:
            self.logger.error(f"Speech clarity analysis failed: {e}")
            return self._empty_results()

    def _empty_results(self) -> Dict[str, Any]:
        return {
            "speech_clarity_raw": None,
            "speech_band_ratio": None,
            "presence_ratio": None,
            "spectral_tilt": None,
            "modulation_depth": None,
        }

    def _sample_segments(self, audio_data: np.ndarray, sample_rate: int) -> List[np.ndarray]:
        total_duration = len(audio_data) / sample_rate

        if total_duration <= 0:
            return []

        if total_duration > 300:
            segment_duration = 8.0
            num_samples = 4
        elif total_duration > 120:
            segment_duration = 6.0
            num_samples = 3
        elif total_duration > 60:
            segment_duration = 5.0
            num_samples = 3
        else:
            segment_duration = min(5.0, total_duration / 3)
            num_samples = 3

        segment_length = int(segment_duration * sample_rate)
        if segment_length <= 0:
            return []

        segments: List[np.ndarray] = []
        skip_start = min(5.0 * sample_rate, len(audio_data) * 0.05)
        skip_end = min(5.0 * sample_rate, len(audio_data) * 0.05)
        usable_length = len(audio_data) - int(skip_start + skip_end)
        usable_start = int(skip_start)

        if usable_length > segment_length * num_samples:
            step = usable_length // (num_samples + 1)
            for i in range(num_samples):
                start_pos = usable_start + (i + 1) * step - segment_length // 2
                start_pos = max(usable_start, min(start_pos, len(audio_data) - segment_length))
                segment = audio_data[start_pos:start_pos + segment_length]
                if len(segment) >= segment_length * 0.8:
                    segments.append(segment)

        if not segments:
            segment_length = min(sample_rate * 2, len(audio_data) // 4)
            if segment_length <= 0:
                return []
            start = len(audio_data) // 4
            segments.append(audio_data[start:start + segment_length])

        return segments

    def _speech_band(self, sample_rate: int) -> Tuple[float, float]:
        low = float(self.config.get("speech_band_low_hz", 300.0))
        high = float(self.config.get("speech_band_high_hz", 3400.0))
        nyquist = sample_rate * 0.5
        return low, min(high, nyquist * 0.95)

    def _presence_band(self, sample_rate: int) -> Tuple[float, float]:
        low = float(self.config.get("presence_low_hz", 4000.0))
        high = float(self.config.get("presence_high_hz", 8000.0))
        nyquist = sample_rate * 0.5
        return min(low, nyquist * 0.95), min(high, nyquist * 0.95)

    def _tilt_band(self, sample_rate: int) -> Tuple[float, float]:
        low = float(self.config.get("tilt_low_hz", 300.0))
        high = float(self.config.get("tilt_high_hz", 6000.0))
        nyquist = sample_rate * 0.5
        return low, min(high, nyquist * 0.95)

    def _bandpass_sos(self, sample_rate: int, low: float, high: float):
        if low >= high:
            return None
        nyquist = sample_rate * 0.5
        low_norm = max(0.0001, low / nyquist)
        high_norm = min(0.999, high / nyquist)
        if low_norm >= high_norm:
            return None
        return scipy.signal.butter(4, [low_norm, high_norm], btype="bandpass", output="sos")

    def _spectrum(self, segment: np.ndarray, sample_rate: int) -> Tuple[np.ndarray, np.ndarray]:
        fft_data = np.fft.rfft(segment)
        freqs = np.fft.rfftfreq(len(segment), 1 / sample_rate)
        magnitude = np.abs(fft_data)
        return freqs, magnitude

    def _speech_spectrum(
        self,
        segment: np.ndarray,
        sample_rate: int,
        speech_low: float,
        speech_high: float,
    ) -> Tuple[np.ndarray, Optional[np.ndarray], Optional[np.ndarray]]:
        if not self.config.get("vad_enabled", True):
            freqs, magnitude = self._spectrum(segment, sample_rate)
            return freqs, magnitude, segment

        frames, freqs = self._frame_audio(segment, sample_rate)
        if frames is None or freqs is None:
            freqs, magnitude = self._spectrum(segment, sample_rate)
            return freqs, magnitude, segment

        band_mask = (freqs >= speech_low) & (freqs <= speech_high)
        energies, zcrs, spectra = self._frame_features(frames, band_mask)
        if energies is None or spectra is None:
            freqs, magnitude = self._spectrum(segment, sample_rate)
            return freqs, magnitude, segment

        speech_mask = self._speech_frames_mask(energies, zcrs)
        if speech_mask is None or not np.any(speech_mask):
            return freqs, None, None

        speech_ratio = float(np.mean(speech_mask))
        min_ratio = float(self.config.get("vad_min_ratio", 0.2))
        min_frames = int(self.config.get("vad_min_frames", 5))
        if speech_ratio < min_ratio or np.sum(speech_mask) < min_frames:
            return freqs, None, None

        speech_spectra = spectra[speech_mask]
        mean_spectrum = np.mean(speech_spectra, axis=0)
        speech_audio = np.concatenate(frames[speech_mask])
        return freqs, mean_spectrum, speech_audio

    def _frame_audio(
        self,
        segment: np.ndarray,
        sample_rate: int,
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray]]:
        frame_ms = float(self.config.get("vad_frame_ms", 30.0))
        hop_ms = float(self.config.get("vad_hop_ms", 10.0))
        frame_len = int(sample_rate * frame_ms / 1000)
        hop_len = int(sample_rate * hop_ms / 1000)

        if frame_len < 128 or hop_len < 64 or len(segment) < frame_len:
            return None, None

        window = np.hanning(frame_len)
        num_frames = 1 + (len(segment) - frame_len) // hop_len
        frames = np.zeros((num_frames, frame_len), dtype=np.float32)

        for idx in range(num_frames):
            start = idx * hop_len
            frame = segment[start:start + frame_len]
            frames[idx] = frame * window

        freqs = np.fft.rfftfreq(frame_len, 1 / sample_rate)
        return frames, freqs

    def _frame_features(
        self,
        frames: np.ndarray,
        band_mask: np.ndarray,
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Optional[np.ndarray]]:
        if frames is None or frames.size == 0:
            return None, None, None

        spectra = np.abs(np.fft.rfft(frames, axis=1))
        power = spectra ** 2
        band_power = np.sum(power[:, band_mask], axis=1)
        if np.max(band_power) <= 0:
            return None, None, None

        zcrs = np.mean(frames[:, :-1] * frames[:, 1:] < 0, axis=1)
        return band_power, zcrs, spectra

    def _speech_frames_mask(self, energies: np.ndarray, zcrs: np.ndarray) -> Optional[np.ndarray]:
        if energies is None or zcrs is None:
            return None
        max_energy = np.max(energies)
        if max_energy <= 0:
            return None
        energy_db = 10 * np.log10(energies / max_energy + 1e-12)
        energy_threshold = float(self.config.get("vad_energy_db", -35.0))
        zcr_min = float(self.config.get("vad_zcr_min", 0.02))
        zcr_max = float(self.config.get("vad_zcr_max", 0.2))
        return (energy_db >= energy_threshold) & (zcrs >= zcr_min) & (zcrs <= zcr_max)

    def _band_ratio(
        self,
        power: np.ndarray,
        freqs: np.ndarray,
        band_low: float,
        band_high: float,
        total_low: float,
        total_high: float,
    ) -> Optional[float]:
        band_mask = (freqs >= band_low) & (freqs <= band_high)
        total_mask = (freqs >= total_low) & (freqs <= total_high)
        band_energy = np.sum(power[band_mask])
        total_energy = np.sum(power[total_mask])
        if total_energy <= 0:
            return None
        ratio = band_energy / total_energy
        return float(self._clamp(ratio))

    def _presence_ratio(
        self,
        power: np.ndarray,
        freqs: np.ndarray,
        speech_low: float,
        speech_high: float,
        presence_low: float,
        presence_high: float,
    ) -> Optional[float]:
        if presence_low >= presence_high:
            return None
        speech_mask = (freqs >= speech_low) & (freqs <= speech_high)
        presence_mask = (freqs >= presence_low) & (freqs <= presence_high)
        speech_energy = np.sum(power[speech_mask])
        presence_energy = np.sum(power[presence_mask])
        if speech_energy <= 0:
            return None
        ratio = presence_energy / speech_energy
        target = float(self.config.get("presence_target_ratio", 0.02))
        if target <= 0:
            return None
        score = ratio / target
        return float(self._clamp(score))

    def _spectral_tilt_score(
        self,
        magnitude: np.ndarray,
        freqs: np.ndarray,
        low: float,
        high: float,
    ) -> Optional[float]:
        mask = (freqs >= low) & (freqs <= high)
        if np.sum(mask) < 5:
            return None
        x = np.log2(freqs[mask])
        y = 20 * np.log10(magnitude[mask] + 1e-12)
        try:
            slope, _ = np.polyfit(x, y, 1)
        except Exception:
            return None
        min_slope = float(self.config.get("tilt_min_db_per_oct", -20.0))
        max_slope = float(self.config.get("tilt_max_db_per_oct", -3.0))
        if max_slope == min_slope:
            return None
        score = (slope - min_slope) / (max_slope - min_slope)
        return float(self._clamp(score))

    def _modulation_depth(
        self,
        segment: np.ndarray,
        sample_rate: int,
        sos,
    ) -> Optional[float]:
        if sos is None:
            return None
        try:
            filtered = scipy.signal.sosfilt(sos, segment)
            envelope = np.abs(scipy.signal.hilbert(filtered))
            step = max(1, int(sample_rate / 100))
            envelope = envelope[::step]
            if envelope.size == 0:
                return None
            p10 = np.percentile(envelope, 10)
            p90 = np.percentile(envelope, 90)
            if p90 <= 0:
                return None
            depth = (p90 - p10) / p90
            return float(self._clamp(depth))
        except Exception:
            return None

    def _spectral_clarity_score(
        self,
        magnitude: np.ndarray,
        freqs: np.ndarray,
    ) -> Optional[float]:
        speech_mask = (freqs >= 80) & (freqs <= 8000)
        speech_freqs = freqs[speech_mask]
        speech_mag = magnitude[speech_mask]
        if speech_mag.size == 0:
            return None

        segment_scores = []

        consonant_mask = (speech_freqs >= 2000) & (speech_freqs <= 8000)
        vowel_mask = (speech_freqs >= 200) & (speech_freqs <= 2000)

        if np.sum(consonant_mask) > 0 and np.sum(vowel_mask) > 0:
            consonant_energy = np.mean(speech_mag[consonant_mask])
            vowel_energy = np.mean(speech_mag[vowel_mask])
            if vowel_energy > 0:
                consonant_ratio = consonant_energy / vowel_energy
                if consonant_ratio > 0.1:
                    consonant_score = min(1.0, consonant_ratio / 0.4)
                else:
                    consonant_score = consonant_ratio / 0.1 * 0.3
                segment_scores.append(consonant_score)

        if speech_mag.size > 10:
            geometric_mean = np.exp(np.mean(np.log(speech_mag + 1e-10)))
            arithmetic_mean = np.mean(speech_mag)
            if arithmetic_mean > 0:
                spectral_flatness = geometric_mean / arithmetic_mean
                flatness_score = min(1.0, spectral_flatness * 10)
                if spectral_flatness > 0.1:
                    flatness_score = max(0.3, 1.0 - (spectral_flatness - 0.1) * 3)
                segment_scores.append(flatness_score)

        if speech_mag.size > 50:
            try:
                window = min(21, speech_mag.size // 3)
                if window >= 5 and window % 2 == 1:
                    smoothed = scipy.signal.savgol_filter(speech_mag, window, 3)
                    peaks, _ = scipy.signal.find_peaks(
                        smoothed,
                        height=np.max(smoothed) * 0.1,
                        distance=10,
                    )
                    formant_score = min(1.0, len(peaks) / 5.0)
                    if len(peaks) == 0:
                        formant_score = 0.2
                    elif len(peaks) > 8:
                        formant_score = 0.6
                    segment_scores.append(formant_score)
            except Exception:
                segment_scores.append(0.6)

        if not segment_scores:
            return None

        return float(np.mean(segment_scores))

    def _finalize_clarity_score(self, scores: List[float]) -> Optional[float]:
        if not scores:
            return None
        final_score = float(np.mean(scores))
        final_score *= 0.9
        if final_score > 0.95:
            final_score = 0.85 + (final_score - 0.95) * 0.5
        return float(self._clamp(final_score))

    def _mean_or_none(self, values: List[float]) -> Optional[float]:
        if not values:
            return None
        return float(np.mean(values))

    def _clamp(self, value: float, low: float = 0.0, high: float = 1.0) -> float:
        return max(low, min(high, value))
