"""
Amplitude Analyzer for Audio Quality Assessment
Analyzes audio amplitude levels, dynamic range, and LUFS loudness
"""

import numpy as np
import librosa
import scipy.signal

class AmplitudeAnalyzer:
    """Analyzes audio amplitude characteristics"""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.min_db = config['min_db']
        self.max_db = config['max_db']
        self.target_lufs = config['target_lufs']
        
    def analyze(self, audio_data, sample_rate):
        """
        Analyze amplitude characteristics of audio
        Returns confidence score between 0.0 and 1.0
        """
        try:
            self.logger.debug("Starting amplitude analysis...")
            
            # Basic validation
            if len(audio_data) == 0:
                self.logger.warning("Empty audio data")
                return {
                    'amplitude_score': 0.0,
                    'rms_dbfs': None,
                    'peak_dbfs': None,
                    'true_peak_dbfs': None,
                    'crest_factor_db': None,
                    'clipping_pct': None,
                    'loudness_lufs': None,
                    'rms_p10_dbfs': None,
                    'rms_p50_dbfs': None,
                    'rms_p90_dbfs': None
                }
                
            # Calculate RMS amplitude
            self.logger.debug("Calculating RMS...")
            rms = np.sqrt(np.mean(audio_data ** 2))
            
            # Convert to dB with safety checks
            if rms > 1e-10:  # Avoid log of very small numbers
                rms_db = 20 * np.log10(rms)
            else:
                self.logger.warning("Audio is too quiet - RMS near zero")
                rms_db = -100.0
                
            # Calculate peak amplitude
            self.logger.debug("Calculating peak...")
            peak = np.max(np.abs(audio_data))
            if peak > 1e-10:
                peak_db = 20 * np.log10(peak)
            else:
                peak_db = -100.0

            # Estimate true peak using lightweight oversampling
            true_peak_db = self.calculate_true_peak_dbfs(audio_data, sample_rate)
                
            # Simple crest factor calculation
            crest_factor_db = peak_db - rms_db if rms > 0 else 0
            
            # Calculate LUFS (Loudness Units relative to Full Scale)
            self.logger.debug("Calculating LUFS...")
            lufs = self.calculate_lufs(audio_data, sample_rate)
            
            # Simple clipping check
            self.logger.debug("Checking for clipping...")
            clipping_percentage = np.sum(np.abs(audio_data) > 0.95) / len(audio_data) * 100
            
            # Sustained RMS percentiles using 400ms windows
            rms_p10_db, rms_p50_db, rms_p90_db = self.calculate_rms_percentiles(
                audio_data, sample_rate, fallback_db=rms_db
            )
            
            # Simplified scoring
            self.logger.debug("Calculating score...")
            if rms <= 1e-10:
                score = 0.2  # Low but not zero score
            else:
                score = self.simple_amplitude_score(rms_db, peak_db, clipping_percentage, lufs)
            
            self.logger.debug(f"Amplitude Analysis Complete:")
            self.logger.debug(f"  RMS: {rms_db:.2f} dB")
            self.logger.debug(f"  Peak: {peak_db:.2f} dB")
            if true_peak_db is not None:
                self.logger.debug(f"  True Peak: {true_peak_db:.2f} dB")
            self.logger.debug(f"  Crest Factor: {crest_factor_db:.2f} dB")
            self.logger.debug(f"  Clipping: {clipping_percentage:.2f}%")
            self.logger.debug(f"  LUFS: {lufs:.2f} LUFS")
            self.logger.debug(f"  RMS P10/P50/P90: {rms_p10_db:.2f}/{rms_p50_db:.2f}/{rms_p90_db:.2f} dB")
            self.logger.debug(f"  Score: {score:.3f}")
            
            return {
                'amplitude_score': score,
                'rms_dbfs': rms_db,
                'peak_dbfs': peak_db,
                'true_peak_dbfs': true_peak_db,
                'crest_factor_db': crest_factor_db,
                'clipping_pct': clipping_percentage,
                'loudness_lufs': lufs,
                'rms_p10_dbfs': rms_p10_db,
                'rms_p50_dbfs': rms_p50_db,
                'rms_p90_dbfs': rms_p90_db
            }
            
        except Exception as e:
            self.logger.error(f"Amplitude analysis failed: {str(e)}")
            return {
                'amplitude_score': 0.0,
                'rms_dbfs': None,
                'peak_dbfs': None,
                'true_peak_dbfs': None,
                'crest_factor_db': None,
                'clipping_pct': None,
                'loudness_lufs': None,
                'rms_p10_dbfs': None,
                'rms_p50_dbfs': None,
                'rms_p90_dbfs': None
            }

    def calculate_true_peak_dbfs(self, audio_data, sample_rate, oversample_factor=4):
        """Estimate true peak using oversampled signal."""
        try:
            if len(audio_data) == 0:
                return None
            oversampled = scipy.signal.resample_poly(audio_data, oversample_factor, 1)
            peak = float(np.max(np.abs(oversampled)))
            if peak <= 1e-10:
                return -100.0
            return 20 * np.log10(peak)
        except Exception as e:
            self.logger.error(f"True peak calculation failed: {str(e)}")
            return None
            
    def calculate_lufs(self, audio_data, sample_rate):
        """
        Calculate LUFS (Loudness Units relative to Full Scale) according to ITU-R BS.1770
        Simplified implementation for broadcast/streaming loudness measurement
        """
        try:
            # Apply K-weighting filter (simplified approximation)
            # This is a simplified version - professional LUFS requires exact ITU-R BS.1770 implementation
            
            # High shelf filter (approximate K-weighting)
            # Frequencies above 1.5kHz get slight boost
            nyquist = sample_rate / 2
            
            if sample_rate >= 8000:  # Ensure we have enough bandwidth
                # Simple high-frequency emphasis (approximation of K-weighting)
                sos = scipy.signal.butter(2, 1500/nyquist, btype='highpass', output='sos')
                k_weighted = scipy.signal.sosfilt(sos, audio_data)
                
                # Apply slight emphasis 
                k_weighted = k_weighted * 1.2
                
                # Combine with original (partial K-weighting approximation)
                k_weighted = 0.7 * audio_data + 0.3 * k_weighted
            else:
                # Not enough bandwidth for proper K-weighting
                k_weighted = audio_data
            
            # Calculate mean square with 400ms sliding window (LUFS standard)
            window_size = int(0.4 * sample_rate)  # 400ms window
            if window_size > len(k_weighted):
                window_size = len(k_weighted)
                
            # Sliding window mean square calculation
            mean_squares = []
            hop_size = window_size // 4  # 100ms hop
            
            for i in range(0, len(k_weighted) - window_size + 1, hop_size):
                window = k_weighted[i:i + window_size]
                mean_square = np.mean(window ** 2)
                if mean_square > 0:
                    mean_squares.append(mean_square)
            
            if not mean_squares:
                return -60.0  # Very quiet
                
            # Calculate integrated loudness
            # Remove bottom 10% and top 5% (gating)
            mean_squares = np.array(mean_squares)
            mean_squares = mean_squares[mean_squares > 0]
            
            if len(mean_squares) == 0:
                return -60.0
                
            # Relative gating (simplified)
            sorted_ms = np.sort(mean_squares)
            gated_start = int(len(sorted_ms) * 0.1)  # Remove bottom 10%
            gated_end = int(len(sorted_ms) * 0.95)   # Remove top 5%
            
            if gated_end <= gated_start:
                integrated_ms = np.mean(sorted_ms)
            else:
                integrated_ms = np.mean(sorted_ms[gated_start:gated_end])
            
            # Convert to LUFS
            lufs = -0.691 + 10 * np.log10(integrated_ms)
            
            return lufs
            
        except Exception as e:
            self.logger.error(f"LUFS calculation failed: {str(e)}")
            # Fallback to RMS-based estimate
            rms = np.sqrt(np.mean(audio_data ** 2))
            if rms > 0:
                return 20 * np.log10(rms) + 0.691  # Rough conversion
            else:
                return -60.0
            
    def calculate_dynamic_range(self, audio_data, percentile=95):
        """Calculate dynamic range using percentile method"""
        try:
            # Calculate short-time RMS in overlapping windows
            window_size = 2048
            hop_length = window_size // 4
            
            rms_values = []
            for i in range(0, len(audio_data) - window_size + 1, hop_length):
                window = audio_data[i:i + window_size]
                rms = np.sqrt(np.mean(window ** 2))
                if rms > 0:
                    rms_values.append(20 * np.log10(rms))
                    
            if not rms_values:
                return 0.0
                
            rms_values = np.array(rms_values)
            
            # Calculate dynamic range as difference between percentiles
            high_percentile = np.percentile(rms_values, percentile)
            low_percentile = np.percentile(rms_values, 100 - percentile)
            
            return high_percentile - low_percentile
            
        except Exception as e:
            self.logger.error(f"Dynamic range calculation failed: {str(e)}")
            return 0.0
            
    def detect_clipping(self, audio_data, threshold=0.99):
        """Detect clipping in audio signal"""
        try:
            # Normalize to find clipping
            abs_audio = np.abs(audio_data)
            max_val = np.max(abs_audio)
            
            if max_val == 0:
                return 0.0
                
            normalized_audio = abs_audio / max_val
            
            # Count samples above threshold
            clipped_samples = np.sum(normalized_audio >= threshold)
            total_samples = len(audio_data)
            
            clipping_percentage = (clipped_samples / total_samples) * 100
            
            return clipping_percentage
            
        except Exception as e:
            self.logger.error(f"Clipping detection failed: {str(e)}")
            return 100.0  # Assume worst case

    def calculate_rms_percentiles(self, audio_data, sample_rate, fallback_db=None):
        """Calculate RMS percentiles using 400ms windows"""
        try:
            window_size = int(0.4 * sample_rate)
            if window_size <= 0:
                return fallback_db, fallback_db, fallback_db
            if window_size > len(audio_data):
                window_size = len(audio_data)
            if window_size == 0:
                return fallback_db, fallback_db, fallback_db

            hop_size = max(1, window_size // 4)
            rms_values = []
            for i in range(0, len(audio_data) - window_size + 1, hop_size):
                window = audio_data[i:i + window_size]
                rms = np.sqrt(np.mean(window ** 2))
                if rms > 1e-12:
                    rms_db = 20 * np.log10(rms)
                else:
                    rms_db = -100.0
                rms_values.append(rms_db)

            if not rms_values:
                return fallback_db, fallback_db, fallback_db

            rms_array = np.array(rms_values)
            p10 = float(np.percentile(rms_array, 10))
            p50 = float(np.percentile(rms_array, 50))
            p90 = float(np.percentile(rms_array, 90))
            return p10, p50, p90
        except Exception as e:
            self.logger.error(f"RMS percentile calculation failed: {str(e)}")
            return fallback_db, fallback_db, fallback_db
            
    def simple_amplitude_score(self, rms_db, peak_db, clipping_percentage, lufs):
        """Calculate simplified amplitude quality score including LUFS"""
        score = 1.0
        
        # LUFS-based scoring using user's target LUFS
        target_lufs = self.config.get('target_lufs', -16.0)  # Use UI setting, default to -16
        
        # Score based on distance from target
        lufs_diff = abs(lufs - target_lufs)
        
        if lufs_diff <= 2.0:  # Within 2 dB of target - excellent
            score *= 1.0
        elif lufs_diff <= 5.0:  # Within 5 dB of target - good
            penalty = (lufs_diff - 2.0) / 3.0 * 0.2  # Scale penalty from 0 to 0.2
            score *= (1.0 - penalty)
        elif lufs_diff <= 10.0:  # Within 10 dB of target - acceptable
            penalty = (lufs_diff - 5.0) / 5.0 * 0.4 + 0.2  # Scale from 0.2 to 0.6
            score *= (1.0 - penalty)
        else:  # More than 10 dB from target - poor
            penalty = min(0.8, 0.6 + (lufs_diff - 10.0) / 20.0 * 0.2)
            score *= (1.0 - penalty)
            
        # Check RMS level (legacy check)
        if rms_db < self.min_db:
            # Too quiet
            penalty = min(1.0, abs(rms_db - self.min_db) / 20.0)
            score *= (1.0 - penalty * 0.3)  # Reduced penalty since LUFS is primary
        elif rms_db > self.max_db:
            # Too loud
            penalty = min(1.0, abs(rms_db - self.max_db) / 10.0)
            score *= (1.0 - penalty * 0.5)  # Reduced penalty since LUFS is primary
            
        # Check for clipping (major penalty)
        if clipping_percentage > 0.1:  # More than 0.1% clipping
            clipping_penalty = min(1.0, clipping_percentage / 5.0)
            score *= (1.0 - clipping_penalty * 0.8)
            
        # Peak level check (near clipping warning)
        if peak_db > -1.0:  # Very close to 0 dB
            score *= 0.7  # Penalty for likely clipping risk
        elif peak_db > -3.0:  # Close to clipping
            score *= 0.9  # Minor penalty
            
        return max(0.0, min(1.0, score))
