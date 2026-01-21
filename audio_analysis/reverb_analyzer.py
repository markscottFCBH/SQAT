"""
Reverb Analyzer for Audio Quality Assessment
Detects excessive reverb that may indicate poor microphone placement
"""

from fractions import Fraction

import numpy as np
import scipy.signal

class ReverbAnalyzer:
    """Analyzes reverb characteristics to detect microphone distance issues"""
    
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.rt60_threshold = config['rt60_threshold']
        self.logger.debug(f"ReverbAnalyzer initialized with RT60 threshold: {self.rt60_threshold} seconds")
        
    def analyze(self, audio_data, sample_rate):
        """
        Analyze reverb characteristics of audio
        Returns confidence score between 0.0 and 1.0
        """
        try:
            self.logger.debug("Starting reverb analysis...")
            
            # Basic validation
            if len(audio_data) < 1024:
                return {
                    'overall_score': 0.8,
                    'spectral_clarity_enabled': False,
                    'spectral_clarity_score': None,
                    'rt60_enabled': False,
                    'reverb_ratio_enabled': False,
                    'reverb_rt60_s': None,
                    'reverb_ratio': None,
                    'speech_clarity_raw': None
                }
            
            # Check which advanced features are enabled
            use_rt60 = self.config.get('rt60_analysis', False)
            use_reverb_ratio = self.config.get('reverb_ratio_analysis', False)

            basic_rt60 = None
            rt60_penalty = 1.0
            if use_rt60:
                # Only run RT60 checks when explicitly enabled.
                basic_rt60 = self.calculate_basic_rt60(audio_data, sample_rate)
                if basic_rt60 > self.rt60_threshold:
                    # More gradual penalty - was too harsh before
                    excess = (basic_rt60 - self.rt60_threshold) / self.rt60_threshold
                    rt60_penalty = max(0.6, 1.0 - excess * 0.3)  # Gentler penalty
                    self.logger.debug(
                        f"RT60 penalty applied: {basic_rt60:.2f}s > {self.rt60_threshold}s threshold, "
                        f"penalty factor: {rt60_penalty:.3f}"
                    )
                else:
                    self.logger.debug(f"No RT60 penalty: {basic_rt60:.2f}s <= {self.rt60_threshold}s threshold")

            # If no advanced features enabled, use simple energy decay analysis
            if not (use_rt60 or use_reverb_ratio):
                simple_score = self.simple_energy_analysis(audio_data)
                final_score = simple_score * rt60_penalty  # Apply RT60 penalty
                return {
                    'overall_score': final_score,
                    'spectral_clarity_enabled': False,
                    'spectral_clarity_score': None,
                    'rt60_enabled': False,
                    'reverb_ratio_enabled': False,
                    'reverb_rt60_s': basic_rt60,
                    'reverb_ratio': None,
                    'speech_clarity_raw': None
                }
            
            # Initialize scores
            scores = []
            
            # RT60 Analysis
            rt60 = None
            if use_rt60:
                rt60 = self.calculate_rt60(audio_data, sample_rate)
                rt60_score = self.score_rt60(rt60)
                scores.append(rt60_score)
                self.logger.debug(f"RT60: {rt60:.3f}s, Score: {rt60_score:.3f}")
            
            # Reverb Ratio Analysis (WARNING: Very slow for long files!)
            reverb_ratio = None
            if use_reverb_ratio:
                reverb_ratio = self.calculate_reverb_ratio(audio_data, sample_rate)
                ratio_score = self.score_reverb_ratio(reverb_ratio)
                scores.append(ratio_score)
                self.logger.debug(f"Reverb Ratio: {reverb_ratio:.3f}, Score: {ratio_score:.3f}")
            
            # Calculate combined score
            if scores:
                final_score = np.mean(scores)
            else:
                final_score = self.simple_energy_analysis(audio_data)
            
            # Apply RT60 penalty to final score (always check reverb regardless of enabled analyses)
            final_score = final_score * rt60_penalty
            
            # Create detailed results
            detailed_results = {
                'overall_score': final_score,
                'spectral_clarity_enabled': False,
                'spectral_clarity_score': None,
                'rt60_enabled': use_rt60,
                'reverb_ratio_enabled': use_reverb_ratio,
                'reverb_rt60_s': rt60 if rt60 is not None else basic_rt60,
                'reverb_ratio': reverb_ratio,
                'speech_clarity_raw': None
            }
            
            self.logger.debug(f"Reverb analysis complete: final score = {final_score:.3f}")
            return detailed_results
            
        except Exception as e:
            self.logger.error(f"Reverb analysis failed: {str(e)}")
            return {
                'overall_score': 0.0,
                'spectral_clarity_enabled': False,
                'spectral_clarity_score': None,
                'rt60_enabled': False,
                'reverb_ratio_enabled': False,
                'reverb_rt60_s': None,
                'reverb_ratio': None,
                'speech_clarity_raw': None
            }
    
    def simple_energy_analysis(self, audio_data):
        """Simple energy decay analysis (original method)"""
        try:
            # Simple energy decay analysis
            frame_size = min(2048, len(audio_data) // 4)
            energy_values = []
            
            for i in range(0, len(audio_data) - frame_size, frame_size):
                frame = audio_data[i:i + frame_size]
                energy = np.sum(frame ** 2)
                energy_values.append(energy)
                
            if len(energy_values) < 3:
                return 0.8  # Not enough data
                
            # Check energy decay pattern
            energy_decay = np.diff(energy_values)
            avg_decay = np.mean(energy_decay)
            
            # Simple scoring based on energy decay
            if avg_decay < -0.001:  # Reasonable decay
                return 0.8
            elif avg_decay < 0:  # Some decay
                return 0.6
            else:  # No decay or increasing (might indicate reverb)
                return 0.4
                
        except Exception:
            return 0.0
    
    def calculate_basic_rt60(self, audio_data, sample_rate):
        """Fast basic RT60 calculation using strategic sampling for general reverb penalty"""
        try:
            total_duration = len(audio_data) / sample_rate
            
            # For very short files, just do a quick check
            if total_duration < 5.0:
                return self._quick_reverb_check(audio_data, sample_rate)
            
            # Use longer segments for better reverb analysis
            # For long files (>5 min), take 10-second segments
            # For medium files (1-5 min), take 5-8 second segments
            if total_duration > 300:  # > 5 minutes
                segment_duration = 10.0
                num_samples = 5  # 5 samples across the file
            elif total_duration > 120:  # > 2 minutes
                segment_duration = 8.0
                num_samples = 4
            elif total_duration > 60:  # > 1 minute
                segment_duration = 5.0
                num_samples = 3
            else:  # 5 seconds to 1 minute
                segment_duration = min(5.0, total_duration / 3)
                num_samples = 3
            
            segment_length = int(segment_duration * sample_rate)
            
            # Get samples distributed across the file, avoiding first/last 5 seconds
            samples = []
            skip_start = min(5.0 * sample_rate, len(audio_data) * 0.05)  # Skip first 5 sec or 5%
            skip_end = min(5.0 * sample_rate, len(audio_data) * 0.05)    # Skip last 5 sec or 5%
            
            usable_length = len(audio_data) - int(skip_start + skip_end)
            usable_start = int(skip_start)
            
            if usable_length > segment_length * num_samples:
                # Distribute samples evenly across usable portion
                step = usable_length // (num_samples + 1)
                for i in range(num_samples):
                    start_pos = usable_start + (i + 1) * step - segment_length // 2
                    start_pos = max(usable_start, min(start_pos, len(audio_data) - segment_length))
                    
                    segment = audio_data[start_pos:start_pos + segment_length]
                    if len(segment) >= segment_length * 0.8:  # At least 80% of expected length
                        samples.append(segment)
                        # Log where we're sampling from
                        start_time = start_pos / sample_rate
                        end_time = (start_pos + len(segment)) / sample_rate
                        self.logger.debug(f"  Sample {i+1}: {start_time:.1f}-{end_time:.1f}s ({len(segment)/sample_rate:.1f}s duration)")
            
            # If no good samples, fall back to middle portion
            if not samples:
                return self._quick_reverb_check(audio_data, sample_rate)
            
            # Analyze each sample and take the worst (highest) RT60
            rt60_estimates = []
            for sample in samples:
                rt60 = self._analyze_sample_rt60(sample, sample_rate)
                rt60_estimates.append(rt60)
            
            # Use the median to avoid outliers
            if rt60_estimates:
                final_rt60 = np.median(rt60_estimates)
                self.logger.debug(f"RT60 from {len(samples)} segments ({segment_duration}s each): {[f'{x:.2f}' for x in rt60_estimates]} -> median: {final_rt60:.2f}s")
                return min(5.0, final_rt60)
            
            return 1.0  # Default moderate value
            
        except Exception as e:
            self.logger.debug(f"Basic RT60 calculation failed: {e}")
            return 1.0  # Default safe value
    
    def _analyze_sample_rt60(self, audio_sample, sample_rate):
        """Analyze a short audio sample for RT60 with more realistic values"""
        try:
            # Quick energy envelope calculation
            frame_size = 1024
            hop_size = 512
            energy_envelope = []
            
            for i in range(0, len(audio_sample) - frame_size, hop_size):
                frame = audio_sample[i:i + frame_size]
                energy = np.mean(frame ** 2)
                energy_envelope.append(energy)
            
            if len(energy_envelope) < 5:
                return 0.8  # Default for short samples
            
            # Find peak and analyze decay from there
            max_energy_idx = np.argmax(energy_envelope)
            
            # Look at decay after peak, but be more lenient
            if max_energy_idx >= len(energy_envelope) - 3:
                # Peak is too late, look at overall decay
                decay_portion = energy_envelope
            else:
                decay_portion = energy_envelope[max_energy_idx:]
            
            if len(decay_portion) < 3:
                return 0.8
            
            # Calculate decay slope more carefully
            decay_db = 10 * np.log10(np.array(decay_portion) + 1e-10)
            time_axis = np.arange(len(decay_db)) * (hop_size / sample_rate)
            
            # Linear fit to get decay rate
            if len(decay_db) > 2:
                slope, _ = np.polyfit(time_axis, decay_db, 1)
                
                # Convert to RT60 with more realistic bounds
                if slope < -5.0:  # Very fast decay (close mic/dry recording)
                    return 0.3
                elif slope < -2.0:  # Good decay
                    rt60 = abs(60 / slope)
                    return min(2.0, max(0.4, rt60))  # Reasonable bounds
                elif slope < -0.5:  # Moderate decay
                    return 1.5
                else:  # Slow/no decay (reverberant)
                    return 2.5  # Don't make it too extreme
            
            return 1.0  # Default moderate value
            
        except Exception:
            return 1.0
    
    def _quick_reverb_check(self, audio_data, sample_rate):
        """Ultra-fast reverb check for short files"""
        try:
            # Just look at energy decay in the middle third
            start = len(audio_data) // 3
            end = 2 * len(audio_data) // 3
            middle_section = audio_data[start:end]
            
            if len(middle_section) < 1024:
                return 0.5
            
            # Simple energy variance check
            frame_size = min(1024, len(middle_section) // 4)
            energies = []
            
            for i in range(0, len(middle_section) - frame_size, frame_size):
                frame = middle_section[i:i + frame_size]
                energy = np.mean(frame ** 2)
                energies.append(energy)
            
            if len(energies) < 3:
                return 0.5
            
            # High variance = reverb/echo effects
            energy_variance = np.var(energies) / (np.mean(energies) + 1e-10)
            
            if energy_variance > 0.5:
                return 2.0  # Likely reverb
            else:
                return 0.8  # Clean
                
        except Exception:
            return 1.0
            
    def calculate_rt60(self, audio_data, sample_rate):
        """Calculate RT60 using Schroeder integration method"""
        try:
            # Use middle portion of audio to avoid silence
            start_idx = len(audio_data) // 4
            end_idx = 3 * len(audio_data) // 4
            audio_segment = audio_data[start_idx:end_idx]
            
            if len(audio_segment) < sample_rate:  # Need at least 1 second
                audio_segment = audio_data
                
            # Calculate squared signal for energy
            squared_signal = audio_segment ** 2
            
            # Reverse integrate (Schroeder integration)
            reversed_signal = squared_signal[::-1]
            integrated = np.cumsum(reversed_signal)
            integrated = integrated[::-1]
            
            # Convert to dB
            with np.errstate(divide='ignore', invalid='ignore'):
                integrated_db = 10 * np.log10(integrated / np.max(integrated))
                
            # Find valid range (remove -inf values)
            valid_mask = np.isfinite(integrated_db)
            if not np.any(valid_mask):
                return 0.0
                
            integrated_db = integrated_db[valid_mask]
            time_axis = np.arange(len(integrated_db)) / sample_rate
            
            if len(integrated_db) < 10:
                return 0.0
                
            # Find RT60 (time for 60dB decay)
            # Look for -5dB and -25dB points and extrapolate
            try:
                idx_5db = np.where(integrated_db <= -5)[0]
                idx_25db = np.where(integrated_db <= -25)[0]
                
                if len(idx_5db) > 0 and len(idx_25db) > 0:
                    t1 = time_axis[idx_5db[0]]
                    t2 = time_axis[idx_25db[0]]
                    
                    # Extrapolate to 60dB decay
                    rt60 = 3 * (t2 - t1)  # 20dB * 3 = 60dB
                    return max(0.0, rt60)
                else:
                    # Fallback: use slope of the decay curve
                    if len(integrated_db) > sample_rate // 10:  # At least 0.1 seconds
                        slope = np.polyfit(time_axis, integrated_db, 1)[0]
                        if slope < 0:
                            rt60 = -60 / slope
                            return max(0.0, rt60)
                            
            except Exception:
                pass
                
            return 0.0
            
        except Exception as e:
            self.logger.error(f"RT60 calculation failed: {str(e)}")
            return 0.0
            
    def calculate_reverb_ratio(self, audio_data, sample_rate):
        """Calculate ratio of reverberant to direct energy using strategic sampling"""
        try:
            processed_audio, processed_sr = self._prepare_reverb_ratio_audio(audio_data, sample_rate)
            total_duration = len(processed_audio) / processed_sr
            
            # Use same sampling strategy as RT60 for consistency
            if total_duration < 5.0:
                segments = [processed_audio]  # Short files, use all
            else:
                # Sample 3-5 segments like RT60 analysis
                if total_duration > 300:  # > 5 minutes
                    segment_duration = 10.0
                    num_samples = 3  # Fewer samples since this is simpler analysis
                elif total_duration > 60:  # > 1 minute  
                    segment_duration = 8.0
                    num_samples = 3
                else:
                    segment_duration = 5.0
                    num_samples = 3
                
                segment_length = int(segment_duration * processed_sr)
                segments = []
                
                # Skip first/last 5 seconds like RT60
                skip_start = min(5.0 * processed_sr, len(processed_audio) * 0.05)
                skip_end = min(5.0 * processed_sr, len(processed_audio) * 0.05)
                usable_length = len(processed_audio) - int(skip_start + skip_end)
                usable_start = int(skip_start)
                
                if usable_length > segment_length * num_samples:
                    step = usable_length // (num_samples + 1)
                    for i in range(num_samples):
                        start_pos = usable_start + (i + 1) * step - segment_length // 2
                        start_pos = max(usable_start, min(start_pos, len(processed_audio) - segment_length))
                        segment = processed_audio[start_pos:start_pos + segment_length]
                        if len(segment) >= segment_length * 0.8:
                            segments.append(segment)
                
                if not segments:  # Fallback
                    segments = [processed_audio[len(processed_audio)//4:3*len(processed_audio)//4]]
            
            # Analyze each segment
            ratios = []
            for segment in segments:
                ratio = self._calculate_segment_reverb_ratio(segment, processed_sr)
                ratios.append(ratio)

            # Return median ratio
            if ratios:
                final_ratio = np.median(ratios)
                self.logger.debug(
                    f"Reverb ratio from {len(segments)} segments: {[f'{x:.3f}' for x in ratios]} -> median: {final_ratio:.3f}"
                )
                return final_ratio
            return 0.0
            
        except Exception as e:
            self.logger.error(f"Reverb ratio calculation failed: {str(e)}")
            return 0.0

    def _prepare_reverb_ratio_audio(self, audio_data, sample_rate):
        """Pre-process full audio once for faster reverb ratio analysis."""
        processed = np.asarray(audio_data, dtype=np.float32)
        sr = float(sample_rate)

        target_sr = float(self.config.get("reverb_ratio_downsample_hz", 8000.0) or 0.0)
        if target_sr > 0.0 and sr > target_sr:
            ratio = Fraction(int(target_sr), int(sr)).limit_denominator(1000)
            processed = scipy.signal.resample_poly(processed, ratio.numerator, ratio.denominator)
            sr = target_sr

        band_low = float(self.config.get("reverb_ratio_bandpass_low_hz", 200.0) or 0.0)
        band_high = float(self.config.get("reverb_ratio_bandpass_high_hz", 4000.0) or 0.0)
        nyquist = sr / 2.0
        if band_low > 0.0 and band_high > band_low and nyquist > band_low:
            low = max(1.0, band_low)
            high = min(band_high, nyquist * 0.95)
            if high > low:
                try:
                    sos = scipy.signal.butter(4, [low / nyquist, high / nyquist], btype='band', output='sos')
                    processed = scipy.signal.sosfilt(sos, processed)
                except Exception:
                    pass

        return processed, sr
    
    def _calculate_segment_reverb_ratio(self, segment, sample_rate):
        """Calculate reverb ratio for a single audio segment"""
        try:
            if len(segment) == 0:
                return 0.0

            # Use autocorrelation to detect echo patterns
            autocorr = np.correlate(segment, segment, mode='full')
            autocorr = autocorr[autocorr.size // 2:]
            
            # Normalize
            autocorr = autocorr / autocorr[0] if autocorr[0] != 0 else autocorr
            
            # Look for secondary peaks (echoes)
            # Skip the first 10ms to avoid direct signal correlation
            min_delay_samples = int(0.01 * sample_rate)
            max_delay_samples = int(0.5 * sample_rate)  # Look within 500ms
            
            if len(autocorr) <= max_delay_samples:
                return 0.0
                
            search_range = autocorr[min_delay_samples:max_delay_samples]
            
            if len(search_range) == 0:
                return 0.0
                
            # Find peaks in autocorrelation
            peaks, _ = scipy.signal.find_peaks(np.abs(search_range), height=0.1)
            
            if len(peaks) > 0:
                # Calculate energy in echo region vs direct signal region
                echo_energy = np.sum(search_range[peaks] ** 2)
                direct_energy = autocorr[0] ** 2
                
                if direct_energy > 0:
                    return echo_energy / direct_energy
                    
            return 0.0
            
        except Exception as e:
            return 0.0

    def calculate_reverb_score(self, rt60, reverb_ratio, spectral_clarity):
        """Calculate overall reverb quality score"""
        score = 1.0
        
        # RT60 penalty
        if rt60 > self.rt60_threshold:
            rt60_penalty = min(1.0, (rt60 - self.rt60_threshold) / self.rt60_threshold)
            score *= (1.0 - rt60_penalty * 0.7)
            
        # Reverb ratio penalty
        if reverb_ratio > 0.2:  # More than 20% reverb energy
            reverb_penalty = min(1.0, reverb_ratio / 0.5)
            score *= (1.0 - reverb_penalty * 0.5)
            
        # Spectral clarity bonus/penalty
        if spectral_clarity < 0.3:
            clarity_penalty = (0.3 - spectral_clarity) / 0.3
            score *= (1.0 - clarity_penalty * 0.3)
        elif spectral_clarity > 0.7:
            clarity_bonus = min(0.2, (spectral_clarity - 0.7) * 0.5)
            score = min(1.0, score + clarity_bonus)
            
        return max(0.0, score)
    
    def score_rt60(self, rt60):
        """Score RT60 measurement"""
        if rt60 > self.rt60_threshold:
            penalty = min(1.0, (rt60 - self.rt60_threshold) / self.rt60_threshold)
            return max(0.0, 1.0 - penalty * 0.8)
        return 1.0
    
    def score_reverb_ratio(self, reverb_ratio):
        """Score reverb ratio measurement"""
        if reverb_ratio > 0.2:  # More than 20% reverb energy is problematic
            penalty = min(1.0, reverb_ratio / 0.5)
            return max(0.0, 1.0 - penalty * 0.7)
        return 1.0
    
    def score_spectral_clarity(self, spectral_clarity):
        """Deprecated: speech clarity now lives in SpeechClarityAnalyzer."""
        return 0.0
