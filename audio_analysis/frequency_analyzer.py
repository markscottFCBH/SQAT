"""
Frequency Analyzer for Audio Quality Assessment
Analyzes frequency response and detects low/high frequency cutoffs
"""

import numpy as np
import scipy.signal
from scipy import fft

class FrequencyAnalyzer:
    """Analyzes frequency characteristics and cutoffs"""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.low_cutoff = config['low_cutoff']
        self.high_cutoff = config['high_cutoff']
        self.muffled_num_low = float(config.get("muffled_num_low_hz", 2000.0))
        self.muffled_num_high = float(config.get("muffled_num_high_hz", 6000.0))
        self.muffled_den_low = float(config.get("muffled_den_low_hz", 300.0))
        self.muffled_den_high = float(config.get("muffled_den_high_hz", 1200.0))
        self.sibilance_num_low = float(config.get("sibilance_num_low_hz", 5000.0))
        self.sibilance_num_high = float(config.get("sibilance_num_high_hz", 10000.0))
        self.sibilance_den_low = float(config.get("sibilance_den_low_hz", 1000.0))
        self.sibilance_den_high = float(config.get("sibilance_den_high_hz", 4000.0))
        
    def analyze(self, audio_data, sample_rate):
        """
        Analyze frequency characteristics of audio
        Returns confidence score between 0.0 and 1.0
        """
        try:
            self.logger.debug("Starting frequency analysis...")
            
            if len(audio_data) < 1024:
                return {
                    'frequency_score': 0.7,
                    'low_cutoff_hz': None,
                    'high_cutoff_hz': None,
                    'muffled_ratio': None,
                    'sibilance_ratio': None
                }
                
            # Simple FFT analysis
            fft_data = np.fft.fft(audio_data)
            frequencies = np.fft.fftfreq(len(fft_data), 1/sample_rate)
            magnitude = np.abs(fft_data)
            
            # Only use positive frequencies
            pos_freqs = frequencies[:len(frequencies)//2]
            pos_magnitude = magnitude[:len(magnitude)//2]
            
            # Check energy in low and high frequency ranges
            low_energy = np.sum(pos_magnitude[(pos_freqs >= 20) & (pos_freqs <= self.low_cutoff)])
            high_energy = np.sum(pos_magnitude[(pos_freqs >= self.high_cutoff) & (pos_freqs <= sample_rate//2)])
            total_energy = np.sum(pos_magnitude)
            
            if total_energy == 0:
                return {
                    'frequency_score': 0.0,
                    'low_cutoff_hz': None,
                    'high_cutoff_hz': None,
                    'muffled_ratio': None,
                    'sibilance_ratio': None
                }
                
            # Simple scoring based on frequency content
            low_ratio = low_energy / total_energy
            high_ratio = high_energy / total_energy
            
            score = 0.5 + (low_ratio * 0.3) + (high_ratio * 0.2)
            score = max(0.0, min(1.0, score))
            
            # Estimate cutoffs using PSD for reporting
            freqs, psd, psd_db = self.calculate_psd(audio_data, sample_rate)
            actual_low_cutoff = self.detect_low_frequency_cutoff(freqs, psd_db) if len(freqs) > 0 else None
            actual_high_cutoff = self.detect_high_frequency_cutoff(freqs, psd_db) if len(freqs) > 0 else None
            muffled_ratio = self._band_energy_ratio(
                freqs,
                psd,
                self.muffled_num_low,
                self.muffled_num_high,
                self.muffled_den_low,
                self.muffled_den_high,
            )
            sibilance_ratio = self._band_energy_ratio(
                freqs,
                psd,
                self.sibilance_num_low,
                self.sibilance_num_high,
                self.sibilance_den_low,
                self.sibilance_den_high,
            )
            
            self.logger.debug(f"Frequency analysis complete: score = {score:.3f}")
            if actual_low_cutoff is not None and actual_high_cutoff is not None:
                self.logger.debug(f"  Low Cutoff: {actual_low_cutoff:.1f} Hz (target: <={self.low_cutoff} Hz)")
                self.logger.debug(f"  High Cutoff: {actual_high_cutoff:.1f} Hz (target: >={self.high_cutoff} Hz)")
            if muffled_ratio is not None:
                self.logger.debug(f"  Muffled Ratio: {muffled_ratio:.3f} (2-6 kHz / 300-1200 Hz)")
            if sibilance_ratio is not None:
                self.logger.debug(f"  Sibilance Ratio: {sibilance_ratio:.3f} (5-10 kHz / 1-4 kHz)")
            
            return {
                'frequency_score': score,
                'low_cutoff_hz': actual_low_cutoff,
                'high_cutoff_hz': actual_high_cutoff,
                'muffled_ratio': muffled_ratio,
                'sibilance_ratio': sibilance_ratio
            }
            
            
        except Exception as e:
            self.logger.error(f"Frequency analysis failed: {str(e)}")
            return {
                'frequency_score': 0.0,
                'low_cutoff_hz': None,
                'high_cutoff_hz': None,
                'muffled_ratio': None,
                'sibilance_ratio': None
            }
            
    def calculate_psd(self, audio_data, sample_rate):
        """Calculate power spectral density"""
        try:
            # Use Welch's method for better frequency resolution
            nperseg = min(8192, len(audio_data) // 4)
            if nperseg < 512:
                nperseg = 512
                
            freqs, psd = scipy.signal.welch(
                audio_data,
                sample_rate,
                nperseg=nperseg,
                noverlap=nperseg // 2,
                scaling='density'
            )
            
            # Convert to dB
            psd_db = 10 * np.log10(psd + 1e-12)  # Add small value to avoid log(0)
            
            return freqs, psd, psd_db
            
        except Exception as e:
            self.logger.error(f"PSD calculation failed: {str(e)}")
            return np.array([]), np.array([]), np.array([])

    def _band_energy_ratio(self, freqs, psd, num_low, num_high, den_low, den_high):
        if freqs is None or psd is None or len(freqs) == 0 or len(psd) == 0:
            return None
        max_freq = freqs[-1]
        num_band = self._clamp_band(num_low, num_high, max_freq)
        den_band = self._clamp_band(den_low, den_high, max_freq)
        if not num_band or not den_band:
            return None
        num_mask = (freqs >= num_band[0]) & (freqs <= num_band[1])
        den_mask = (freqs >= den_band[0]) & (freqs <= den_band[1])
        num_energy = np.sum(psd[num_mask])
        den_energy = np.sum(psd[den_mask])
        if den_energy <= 0:
            return None
        ratio = num_energy / den_energy
        return float(max(0.0, ratio))

    def _clamp_band(self, low, high, max_freq):
        low = max(0.0, low)
        high = min(high, max_freq * 0.95)
        if low >= high:
            return None
        return (low, high)
            
    def detect_low_frequency_cutoff(self, freqs, psd_db):
        """Detect low frequency cutoff point"""
        try:
            if len(freqs) == 0 or len(psd_db) == 0:
                return 0.0
                
            # Find the frequency range to analyze (20 Hz to 500 Hz)
            low_freq_mask = (freqs >= 20) & (freqs <= 500)
            if not np.any(low_freq_mask):
                return 0.0
                
            low_freqs = freqs[low_freq_mask]
            low_psd = psd_db[low_freq_mask]
            
            if len(low_freqs) < 2:
                return 0.0
                
            # Find reference level (median in 200-500 Hz range)
            ref_mask = (low_freqs >= 200) & (low_freqs <= 500)
            if np.any(ref_mask):
                ref_level = np.median(low_psd[ref_mask])
            else:
                ref_level = np.median(low_psd)
                
            # Find -3dB point below reference
            cutoff_threshold = ref_level - 3.0
            
            # Search from low to high frequency
            for i, (freq, power) in enumerate(zip(low_freqs, low_psd)):
                if power >= cutoff_threshold:
                    return freq
                    
            return low_freqs[0]  # Return lowest frequency if no cutoff found
            
        except Exception as e:
            self.logger.error(f"Low frequency cutoff detection failed: {str(e)}")
            return 0.0
            
    def detect_high_frequency_cutoff(self, freqs, psd_db):
        """Detect high frequency cutoff point"""
        try:
            if len(freqs) == 0 or len(psd_db) == 0:
                return 0.0
                
            # Find the frequency range to analyze (8 kHz to Nyquist)
            max_freq = freqs[-1]
            high_freq_mask = (freqs >= 8000) & (freqs <= max_freq)
            if not np.any(high_freq_mask):
                return max_freq
                
            high_freqs = freqs[high_freq_mask]
            high_psd = psd_db[high_freq_mask]
            
            if len(high_freqs) < 2:
                return max_freq
                
            # Find reference level (median in 8-12 kHz range)
            ref_mask = (high_freqs >= 8000) & (high_freqs <= 12000)
            if np.any(ref_mask):
                ref_level = np.median(high_psd[ref_mask])
            else:
                ref_level = np.median(high_psd)
                
            # Find -3dB point below reference
            cutoff_threshold = ref_level - 3.0
            
            # Search from high to low frequency
            for i in range(len(high_freqs) - 1, -1, -1):
                freq = high_freqs[i]
                power = high_psd[i]
                if power >= cutoff_threshold:
                    return freq
                    
            return high_freqs[-1]  # Return highest frequency if no cutoff found
            
        except Exception as e:
            self.logger.error(f"High frequency cutoff detection failed: {str(e)}")
            return 0.0
            
    def analyze_frequency_flatness(self, freqs, psd_db):
        """Analyze frequency response flatness in speech range"""
        try:
            if len(freqs) == 0 or len(psd_db) == 0:
                return 0.0
                
            # Focus on speech frequency range (300 Hz - 3400 Hz)
            speech_mask = (freqs >= 300) & (freqs <= 3400)
            if not np.any(speech_mask):
                return 0.5  # Neutral score
                
            speech_freqs = freqs[speech_mask]
            speech_psd = psd_db[speech_mask]
            
            if len(speech_psd) < 10:
                return 0.5
                
            # Calculate standard deviation of power levels
            psd_std = np.std(speech_psd)
            
            # Good flatness should have low standard deviation
            # Convert to score (lower std = higher score)
            if psd_std <= 3.0:  # Very flat response
                flatness_score = 1.0
            elif psd_std <= 6.0:  # Acceptable response
                flatness_score = 1.0 - (psd_std - 3.0) / 3.0 * 0.3
            elif psd_std <= 12.0:  # Poor response
                flatness_score = 0.7 - (psd_std - 6.0) / 6.0 * 0.5
            else:  # Very poor response
                flatness_score = max(0.0, 0.2 - (psd_std - 12.0) / 10.0 * 0.2)
                
            return flatness_score
            
        except Exception as e:
            self.logger.error(f"Frequency flatness analysis failed: {str(e)}")
            return 0.5
            
    def detect_frequency_gaps(self, freqs, psd_db):
        """Detect frequency gaps or deep notches"""
        try:
            if len(freqs) == 0 or len(psd_db) == 0:
                return 0.0
                
            # Focus on audible frequency range (20 Hz - 20 kHz)
            audible_mask = (freqs >= 20) & (freqs <= 20000)
            if not np.any(audible_mask):
                return 0.5
                
            audible_freqs = freqs[audible_mask]
            audible_psd = psd_db[audible_mask]
            
            if len(audible_psd) < 20:
                return 0.5
                
            # Calculate moving average to find baseline
            window_size = max(5, len(audible_psd) // 20)
            baseline = np.convolve(audible_psd, np.ones(window_size)/window_size, mode='same')
            
            # Find deviations from baseline
            deviations = audible_psd - baseline
            
            # Look for significant negative deviations (gaps/notches)
            gap_threshold = -10.0  # dB below baseline
            significant_gaps = deviations < gap_threshold
            
            if not np.any(significant_gaps):
                return 1.0  # No gaps found
                
            # Calculate gap severity
            gap_percentage = np.sum(significant_gaps) / len(significant_gaps)
            avg_gap_depth = np.mean(np.abs(deviations[significant_gaps]))
            
            # Calculate score based on gap severity
            gap_score = 1.0 - min(1.0, gap_percentage * 2.0 + avg_gap_depth / 20.0)
            
            return max(0.0, gap_score)
            
        except Exception as e:
            self.logger.error(f"Frequency gaps detection failed: {str(e)}")
            return 0.5
            
    def calculate_frequency_score(self, actual_low_cutoff, actual_high_cutoff, 
                                flatness_score, gaps_score):
        """Calculate overall frequency quality score"""
        score = 1.0
        
        # Low frequency cutoff penalty
        if actual_low_cutoff > self.low_cutoff:
            low_penalty = min(1.0, (actual_low_cutoff - self.low_cutoff) / self.low_cutoff)
            score *= (1.0 - low_penalty * 0.4)
            
        # High frequency cutoff penalty
        if actual_high_cutoff < self.high_cutoff:
            high_penalty = min(1.0, (self.high_cutoff - actual_high_cutoff) / self.high_cutoff)
            score *= (1.0 - high_penalty * 0.4)
            
        # Frequency flatness contribution
        score *= (0.7 + 0.3 * flatness_score)
        
        # Frequency gaps contribution
        score *= (0.8 + 0.2 * gaps_score)
        
        return max(0.0, score)

