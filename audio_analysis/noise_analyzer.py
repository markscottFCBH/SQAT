"""
Noise Analyzer for Audio Quality Assessment
Detects excessive background noise and calculates signal-to-noise ratio
"""

from fractions import Fraction

import numpy as np
import scipy.signal
from scipy import fft

class NoiseAnalyzer:
    """Analyzes noise characteristics and signal-to-noise ratio"""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.snr_threshold = config['snr_threshold']
        
    def analyze(self, audio_data, sample_rate):
        """
        Analyze noise characteristics of audio
        Returns confidence score between 0.0 and 1.0
        """
        try:
            self.logger.debug("Starting noise analysis...")
            
            if len(audio_data) < 1024:
                return {
                    'noise_score': 0.7,
                    'snr_db': None,
                    'stationary_noise_db': None,
                    'noise_spectrum_score': None,
                    'impulse_noise_score': None,
                    'hum_ratio': None
                }
            
            # Use comprehensive noise analysis instead of simple SNR
            snr = self.calculate_snr(audio_data, sample_rate)
            stationary_noise_level = self.detect_stationary_noise(audio_data, sample_rate)
            noise_spectrum_score = self.analyze_noise_spectrum(audio_data, sample_rate)
            impulse_noise_score = self.detect_impulse_noise(audio_data, sample_rate)
            hum_ratio = self.detect_hum_ratio(audio_data, sample_rate)
            plosive_results = self.detect_plosive_pops(audio_data, sample_rate)
            
            # Calculate overall noise score
            noise_score = self.calculate_noise_score(
                snr, stationary_noise_level, noise_spectrum_score, impulse_noise_score
            )
            
            self.logger.debug(f"Noise Analysis:")
            self.logger.debug(f"  SNR: {snr:.2f} dB (target: ≥{self.snr_threshold} dB)")
            self.logger.debug(f"  Stationary Noise Level: {stationary_noise_level:.2f} dB")
            self.logger.debug(f"  Noise Spectrum Score: {noise_spectrum_score:.3f}")
            self.logger.debug(f"  Impulse Noise Score: {impulse_noise_score:.3f}")
            if hum_ratio is not None:
                self.logger.debug(f"  Hum Ratio: {hum_ratio:.3f}")
            if plosive_results and plosive_results.get("count", 0) > 0:
                peaks = plosive_results.get("peak_times", [])
                peak_display = ", ".join([f"{t:.2f}s" for t in peaks[:5]])
                self.logger.debug(f"  Plosive Pops: {plosive_results['count']} (peaks at {peak_display})")
                plosive_rate = plosive_results.get("events_per_min")
                if plosive_rate is not None:
                    self.logger.debug(f"  Plosive Rate: {plosive_rate:.1f} per min")
            self.logger.debug(f"  Final Noise Score: {noise_score:.3f}")
            
            return {
                'noise_score': noise_score,
                'snr_db': snr,
                'stationary_noise_db': stationary_noise_level,
                'noise_spectrum_score': noise_spectrum_score,
                'impulse_noise_score': impulse_noise_score,
                'hum_ratio': hum_ratio,
                'plosive_event_count': plosive_results.get("count", 0) if plosive_results else 0,
                'plosive_peak_ratio': plosive_results.get("peak_ratio") if plosive_results else None,
                'plosive_event_rate_per_min': plosive_results.get("events_per_min") if plosive_results else None,
                'plosive_event_times': plosive_results.get("peak_times") if plosive_results else []
            }
            
        except Exception as e:
            self.logger.error(f"Noise analysis failed: {str(e)}")
            return {
                'noise_score': 0.0,
                'snr_db': None,
                'stationary_noise_db': None,
                'noise_spectrum_score': None,
                'impulse_noise_score': None,
                'hum_ratio': None,
                'plosive_event_count': None,
                'plosive_peak_ratio': None,
                'plosive_event_times': []
            }
            
    def calculate_snr(self, audio_data, sample_rate):
        """Calculate signal-to-noise ratio using spectral subtraction method"""
        try:
            # Split audio into segments for analysis
            segment_length = int(sample_rate * 0.5)  # 0.5 second segments
            if len(audio_data) < segment_length * 2:
                segment_length = len(audio_data) // 4
                
            if segment_length < 1024:
                # Too short for reliable analysis
                return self.simple_snr_estimate(audio_data)
                
            segments = []
            for i in range(0, len(audio_data) - segment_length + 1, segment_length // 2):
                segment = audio_data[i:i + segment_length]
                segments.append(segment)
                
            if len(segments) < 2:
                return self.simple_snr_estimate(audio_data)
                
            # Calculate power for each segment
            segment_powers = []
            for segment in segments:
                power = np.mean(segment ** 2)
                segment_powers.append(power)
                
            segment_powers = np.array(segment_powers)
            
            # Assume quietest segments represent noise floor
            noise_percentile = 25  # Bottom 25% are likely noise
            noise_power = np.percentile(segment_powers, noise_percentile)
            
            # Signal power is the median of all segments
            signal_power = np.median(segment_powers)
            
            if noise_power <= 0 or signal_power <= 0:
                return self.simple_snr_estimate(audio_data)
                
            # Calculate SNR in dB
            snr = 10 * np.log10(signal_power / noise_power)
            
            return max(0.0, snr)
            
        except Exception as e:
            self.logger.error(f"SNR calculation failed: {str(e)}")
            return 0.0
            
    def simple_snr_estimate(self, audio_data):
        """Simple SNR estimation for short audio"""
        try:
            # Calculate RMS of entire signal
            rms_signal = np.sqrt(np.mean(audio_data ** 2))
            
            # Estimate noise as the minimum RMS in sliding windows
            window_size = min(1024, len(audio_data) // 10)
            if window_size < 64:
                return 10.0  # Default reasonable value
                
            min_rms = float('inf')
            for i in range(0, len(audio_data) - window_size + 1, window_size // 2):
                window = audio_data[i:i + window_size]
                window_rms = np.sqrt(np.mean(window ** 2))
                min_rms = min(min_rms, window_rms)
                
            if min_rms <= 0 or rms_signal <= 0:
                return 10.0
                
            snr = 20 * np.log10(rms_signal / min_rms)
            return max(0.0, snr)
            
        except Exception as e:
            self.logger.error(f"Simple SNR estimation failed: {str(e)}")
            return 10.0
            
    def detect_stationary_noise(self, audio_data, sample_rate):
        """Detect and measure stationary background noise"""
        try:
            # Use spectral analysis to detect consistent noise components
            nperseg = min(2048, len(audio_data) // 8)
            if nperseg < 256:
                nperseg = 256
                
            f, t, Sxx = scipy.signal.spectrogram(
                audio_data,
                sample_rate,
                nperseg=nperseg,
                noverlap=nperseg // 2
            )
            
            if Sxx.size == 0:
                return -60.0  # Default low noise level
                
            # Calculate spectral variance across time
            spectral_variance = np.var(Sxx, axis=1)
            spectral_mean = np.mean(Sxx, axis=1)
            
            # Identify frequency bins with low variance (stationary components)
            variance_ratio = spectral_variance / (spectral_mean + 1e-12)
            stationary_mask = variance_ratio < 0.1  # Low variance indicates stationarity
            
            if not np.any(stationary_mask):
                return -60.0
                
            # Calculate noise level from stationary components
            stationary_power = np.mean(spectral_mean[stationary_mask])
            
            if stationary_power <= 0:
                return -60.0
                
            noise_level_db = 10 * np.log10(stationary_power)
            
            return noise_level_db
            
        except Exception as e:
            self.logger.error(f"Stationary noise detection failed: {str(e)}")
            return -60.0
            
    def analyze_noise_spectrum(self, audio_data, sample_rate):
        """Analyze the spectral characteristics of noise"""
        try:
            # Calculate power spectral density
            freqs, psd = scipy.signal.welch(
                audio_data,
                sample_rate,
                nperseg=min(2048, len(audio_data) // 4),
                scaling='density'
            )
            
            if len(psd) == 0:
                return 0.5
                
            # Convert to dB
            psd_db = 10 * np.log10(psd + 1e-12)
            
            # Analyze noise color (spectral slope)
            # Focus on mid-frequency range (200 Hz - 2 kHz)
            mid_freq_mask = (freqs >= 200) & (freqs <= 2000)
            if not np.any(mid_freq_mask):
                return 0.5
                
            mid_freqs = freqs[mid_freq_mask]
            mid_psd = psd_db[mid_freq_mask]
            
            if len(mid_freqs) < 10:
                return 0.5
                
            # Calculate spectral slope
            try:
                slope, _ = np.polyfit(np.log10(mid_freqs), mid_psd, 1)
            except:
                slope = 0.0
                
            # Evaluate noise characteristics
            # White noise: slope ≈ 0
            # Pink noise: slope ≈ -10 dB/decade
            # Brown noise: slope ≈ -20 dB/decade
            
            if abs(slope) < 5:  # Close to white noise (acceptable)
                spectrum_score = 0.8
            elif abs(slope + 10) < 5:  # Close to pink noise (natural)
                spectrum_score = 1.0
            elif abs(slope + 20) < 10:  # Brown-ish noise
                spectrum_score = 0.6
            else:  # Unusual spectral characteristic
                spectrum_score = 0.3
                
            return spectrum_score
            
        except Exception as e:
            self.logger.error(f"Noise spectrum analysis failed: {str(e)}")
            return 0.5
            
    def detect_impulse_noise(self, audio_data, sample_rate):
        """Detect impulse noise (clicks, pops, dropouts)"""
        try:
            # Calculate signal derivative to detect sharp transients
            signal_diff = np.diff(audio_data)
            
            # Calculate threshold based on signal statistics
            diff_std = np.std(signal_diff)
            threshold = 5 * diff_std  # 5 sigma threshold
            
            # Count impulses
            impulses = np.abs(signal_diff) > threshold
            impulse_count = np.sum(impulses)
            
            # Calculate impulse rate (impulses per second)
            duration = len(audio_data) / sample_rate
            impulse_rate = impulse_count / duration if duration > 0 else 0
            
            # Score based on impulse rate
            if impulse_rate < 0.1:  # Less than 0.1 impulses per second
                impulse_score = 1.0
            elif impulse_rate < 0.5:  # Less than 0.5 impulses per second
                impulse_score = 1.0 - (impulse_rate - 0.1) / 0.4 * 0.3
            elif impulse_rate < 2.0:  # Less than 2 impulses per second
                impulse_score = 0.7 - (impulse_rate - 0.5) / 1.5 * 0.5
            else:  # High impulse rate
                impulse_score = max(0.0, 0.2 - (impulse_rate - 2.0) / 5.0 * 0.2)
                
            return impulse_score
            
        except Exception as e:
            self.logger.error(f"Impulse noise detection failed: {str(e)}")
            return 0.5

    def detect_hum_ratio(self, audio_data, sample_rate):
        """Estimate low-band hum/buzz prominence using 50/60 Hz peak ratios."""
        try:
            if len(audio_data) < 1024:
                return None

            nperseg = min(8192, len(audio_data) // 4)
            if nperseg < 1024:
                nperseg = 1024

            freqs, psd = scipy.signal.welch(
                audio_data,
                sample_rate,
                nperseg=nperseg,
                noverlap=nperseg // 2,
                scaling='density'
            )
            if len(psd) == 0:
                return None

            low_mask = (freqs >= 20) & (freqs <= 300)
            if not np.any(low_mask):
                return None

            low_psd = psd[low_mask]
            low_freqs = freqs[low_mask]
            median_low = float(np.median(low_psd))
            if median_low <= 0:
                return 0.0

            bin_width = float(freqs[1] - freqs[0]) if len(freqs) > 1 else 0.0
            window_hz = max(2.0, bin_width / 2.0)

            def peak_at(center_hz):
                band = (low_freqs >= center_hz - window_hz) & (low_freqs <= center_hz + window_hz)
                return float(np.max(low_psd[band])) if np.any(band) else 0.0

            def harmonic_peak(base_hz):
                peaks = []
                harmonic = 1
                while base_hz * harmonic <= 300:
                    peaks.append(peak_at(base_hz * harmonic))
                    harmonic += 1
                return max(peaks) if peaks else 0.0

            peak_energy = max(harmonic_peak(50.0), harmonic_peak(60.0))
            peak_ratio = peak_energy / median_low

            target_ratio = float(self.config.get("hum_peak_ratio_target", 50.0))
            if target_ratio <= 0:
                return 0.0

            normalized = min(1.0, peak_ratio / target_ratio)

            persistence_min = float(self.config.get("hum_persistence_min", 0.4))
            persistence_ratio_min = float(self.config.get("hum_persistence_ratio_min", 0.5))
            persistence_ratio_min = max(0.0, min(1.0, persistence_ratio_min))
            if persistence_min > 0:
                seg_len = min(2048, len(audio_data) // 4)
                if seg_len < 512:
                    seg_len = 512
                spec_freqs, _, spec = scipy.signal.spectrogram(
                    audio_data,
                    sample_rate,
                    nperseg=seg_len,
                    noverlap=seg_len // 2,
                    scaling='density'
                )
                if spec.size > 0:
                    spec_low_mask = (spec_freqs >= 20) & (spec_freqs <= 300)
                    if np.any(spec_low_mask):
                        low_spec = spec[spec_low_mask, :]
                        low_freqs_spec = spec_freqs[spec_low_mask]
                        median_low_frame = np.median(low_spec, axis=0) + 1e-12
                        spec_bin_width = float(spec_freqs[1] - spec_freqs[0]) if len(spec_freqs) > 1 else 0.0
                        spec_window_hz = max(2.0, spec_bin_width / 2.0)

                        def harmonic_peak_series(base_hz):
                            peaks = np.zeros(low_spec.shape[1])
                            harmonic = 1
                            while base_hz * harmonic <= 300:
                                center = base_hz * harmonic
                                band = (low_freqs_spec >= center - spec_window_hz) & (
                                    low_freqs_spec <= center + spec_window_hz
                                )
                                if np.any(band):
                                    peaks = np.maximum(peaks, np.max(low_spec[band, :], axis=0))
                                harmonic += 1
                            return peaks

                        peak_series = np.maximum(
                            harmonic_peak_series(50.0),
                            harmonic_peak_series(60.0)
                        )
                        peak_ratio_frames = peak_series / median_low_frame
                        normalized_frames = np.minimum(1.0, peak_ratio_frames / target_ratio)
                        persistence = float(np.mean(normalized_frames >= persistence_ratio_min))
                        if persistence < persistence_min:
                            return 0.0

                        stable_mask = normalized_frames >= persistence_ratio_min
                        if np.sum(stable_mask) < 3:
                            return 0.0
                        selected = peak_ratio_frames[stable_mask]
                        mean_selected = float(np.mean(selected))
                        if mean_selected <= 0:
                            return 0.0
                        stability_cv = float(np.std(selected) / mean_selected)
                        stability_max_cv = float(self.config.get("hum_stability_max_cv", 0.6))
                        if stability_cv > stability_max_cv:
                            return 0.0

            return max(0.0, normalized)

        except Exception as e:
            self.logger.error(f"Hum detection failed: {str(e)}")
            return None

    def detect_plosive_pops(self, audio_data, sample_rate):
        """Detect strong plosive pops using low-frequency transients."""
        try:
            if len(audio_data) < 1024:
                return {"count": 0, "peak_ratio": None, "peak_times": []}

            target_sr = float(self.config.get("plosive_target_sr", 16000.0))
            signal = np.asarray(audio_data, dtype=np.float32)
            sr = float(sample_rate)

            if target_sr > 0.0 and sr > target_sr:
                ratio = Fraction(int(target_sr), int(sr)).limit_denominator(1000)
                signal = scipy.signal.resample_poly(signal, ratio.numerator, ratio.denominator)
                sr = target_sr

            frame_ms = float(self.config.get("plosive_frame_ms", 20.0))
            hop_ms = float(self.config.get("plosive_hop_ms", 10.0))
            frame = max(1, int(frame_ms / 1000.0 * sr))
            hop = max(1, int(hop_ms / 1000.0 * sr))

            if len(signal) < frame:
                return {"count": 0, "peak_ratio": None, "peak_times": []}

            low_band = self._plosive_bandpass(signal, sr, 20.0, 200.0)
            mid_band = self._plosive_bandpass(signal, sr, 200.0, 1200.0)
            broad_band = self._plosive_bandpass(signal, sr, 20.0, 4000.0)

            low_rms = self._plosive_rms_frames(low_band, frame, hop)
            mid_rms = self._plosive_rms_frames(mid_band, frame, hop)
            broad_rms = self._plosive_rms_frames(broad_band, frame, hop)
            if low_rms.size == 0 or mid_rms.size == 0:
                return {"count": 0, "peak_ratio": None, "peak_times": []}

            ratio = low_rms / (mid_rms + 1e-8)
            low_broad_ratio = low_rms / (broad_rms + 1e-8)
            mid_broad_ratio = mid_rms / (broad_rms + 1e-8)
            low_db = 20 * np.log10(low_rms + 1e-8)
            broad_db = 20 * np.log10(broad_rms + 1e-8)
            low_db_delta = np.diff(low_db, prepend=low_db[0])
            times = (np.arange(len(ratio)) * hop + frame / 2) / sr

            ratio_min = float(self.config.get("plosive_ratio_min", 7.0))
            low_db_min = float(self.config.get("plosive_low_db_min", -37.0))
            broad_db_min = float(self.config.get("plosive_broad_db_min", -45.0))
            low_broad_ratio_min = float(self.config.get("plosive_low_broad_ratio_min", 0.6))
            mid_broad_ratio_max = float(self.config.get("plosive_mid_broad_ratio_max", 0.35))
            min_gap = float(self.config.get("plosive_min_gap_s", 0.08))
            max_duration = float(self.config.get("plosive_max_duration_s", 0.12))
            attack_db = float(self.config.get("plosive_attack_db", 6.0))

            db_over_median = float(self.config.get("plosive_db_over_median", 0.0))
            median_window_s = float(self.config.get("plosive_median_window_s", 0.0))
            spike_mask = np.zeros_like(low_db, dtype=bool)
            if db_over_median > 0.0 and median_window_s > 0.0:
                window_frames = int(round(median_window_s / (hop / sr)))
                if window_frames < 1:
                    window_frames = 1
                if window_frames % 2 == 0:
                    window_frames += 1
                if window_frames > len(low_db):
                    window_frames = len(low_db) if len(low_db) % 2 == 1 else max(1, len(low_db) - 1)
                if window_frames >= 1 and len(low_db) >= window_frames:
                    local_median = scipy.signal.medfilt(low_db, kernel_size=window_frames)
                    spike_mask = (low_db - local_median) >= db_over_median

            mask = (
                (low_db >= low_db_min)
                & (broad_db >= broad_db_min)
                & (low_broad_ratio >= low_broad_ratio_min)
                & (mid_broad_ratio <= mid_broad_ratio_max)
                & ((ratio >= ratio_min) | spike_mask)
            )
            idx = np.where(mask)[0]
            if idx.size == 0:
                return {"count": 0, "peak_ratio": None, "peak_times": []}

            events = []
            start = idx[0]
            prev = idx[0]
            for i in idx[1:]:
                if (times[i] - times[prev]) <= min_gap:
                    prev = i
                    continue
                events.append((start, prev))
                start = i
                prev = i
            events.append((start, prev))

            peak_times = []
            peak_ratio = None
            for s, e in events:
                if max_duration > 0.0 and (times[e] - times[s]) > max_duration:
                    continue
                if attack_db > 0.0:
                    delta_max = float(np.max(low_db_delta[s:e + 1]))
                    if delta_max < attack_db:
                        continue
                segment = slice(s, e + 1)
                peak_idx = s + int(np.argmax(ratio[segment]))
                peak_times.append(float(times[peak_idx]))
                peak_ratio = max(peak_ratio or 0.0, float(ratio[peak_idx]))

            duration = len(signal) / sr if sr > 0 else 0.0
            events_per_min = (len(events) / duration * 60.0) if duration > 0 else None

            return {
                "count": len(events),
                "peak_ratio": peak_ratio,
                "peak_times": sorted(peak_times),
                "events_per_min": events_per_min
            }

        except Exception as e:
            self.logger.error(f"Plosive detection failed: {str(e)}")
            return {"count": 0, "peak_ratio": None, "peak_times": []}

    def _plosive_bandpass(self, audio_data, sample_rate, low_hz, high_hz):
        nyquist = sample_rate / 2.0
        low = max(low_hz, 1.0)
        high = min(high_hz, nyquist * 0.95)
        if high <= low:
            return audio_data
        sos = scipy.signal.butter(4, [low / nyquist, high / nyquist], btype='band', output='sos')
        return scipy.signal.sosfilt(sos, audio_data)

    def _plosive_rms_frames(self, audio_data, frame, hop):
        if len(audio_data) < frame:
            return np.array([])
        shape = (1 + (len(audio_data) - frame) // hop, frame)
        strides = (audio_data.strides[0] * hop, audio_data.strides[0])
        frames = np.lib.stride_tricks.as_strided(audio_data, shape=shape, strides=strides)
        return np.sqrt(np.mean(frames ** 2, axis=1))
            
    def calculate_noise_score(self, snr, stationary_noise_level, 
                            noise_spectrum_score, impulse_noise_score):
        """Calculate overall noise quality score"""
        score = 1.0
        
        # SNR penalty (most important factor)
        if snr < self.snr_threshold:
            snr_penalty = min(1.0, (self.snr_threshold - snr) / self.snr_threshold)
            score *= (1.0 - snr_penalty * 0.8)
            
        # Stationary noise penalty
        if stationary_noise_level > -40:  # Above -40 dB is concerning
            noise_penalty = min(1.0, (stationary_noise_level + 40) / 20)
            score *= (1.0 - noise_penalty * 0.3)
            
        # Noise spectrum contribution
        score *= (0.8 + 0.2 * noise_spectrum_score)
        
        # Impulse noise contribution
        score *= (0.9 + 0.1 * impulse_noise_score)
        
        return max(0.0, score)
