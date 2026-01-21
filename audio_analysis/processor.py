"""
Audio Processor for Quality Analysis
Main processing engine that coordinates all quality metrics
"""

import os
import glob
import numpy as np
import torch
import torchaudio
import traceback
from PyQt5.QtCore import QObject, pyqtSignal
from .analysis_pipeline import AnalysisPipeline

class AudioProcessor(QObject):
    """Main audio processing class"""
    
    progress_signal = pyqtSignal(int)
    file_result_signal = pyqtSignal(dict)
    finished_signal = pyqtSignal()
    
    def __init__(self, config, logger):
        super().__init__()
        self.config = config
        self.logger = logger
        self.should_stop = False
        
        self.pipeline = AnalysisPipeline(config, logger)
        self.thresholds = self.pipeline.thresholds
        self.thresholds_path = self.pipeline.thresholds_path
        
        # Supported audio formats
        self.supported_formats = ['.wav', '.mp3', '.flac', '.aac', '.ogg', '.m4a', '.opus']
        
    def process_folder(self):
        """Process all audio files in the specified folder"""
        try:
            input_folder = self.config.get('input_folder', '')
            input_files = self.config.get('input_files') or []
            confidence_threshold = self.config['confidence_threshold']
            
            self.logger.info("*" * 80)
            self.logger.info("AUDIO QUALITY ANALYSIS SESSION STARTED")
            self.logger.info("*" * 80)
            if input_files:
                self.logger.info(f"Input Files: {len(input_files)} selected")
            else:
                self.logger.info(f"Input Folder: {input_folder}")
            self.logger.info(f"Confidence Threshold: {confidence_threshold}")
            if self.thresholds_path:
                self.logger.info(f"Thresholds YAML: {self.thresholds_path}")
            self.logger.info("")
            
            # Find all audio files
            if input_files:
                audio_files = input_files
            else:
                audio_files = self.find_audio_files(input_folder)
            
            if not audio_files:
                self.logger.warning("No audio files found in the specified folder")
                self.finished_signal.emit()
                return
                
            self.logger.info(f"Found {len(audio_files)} audio files to process:")
            for i, file_path in enumerate(audio_files, 1):
                self.logger.info(f"  {i}. {os.path.basename(file_path)}")
            self.logger.info("")
            self.logger.info("Starting individual file analysis...")
            self.logger.info("")
            
            # Process each file
            total_files = len(audio_files)
            passed_files = 0
            failed_files = 0
            file_results = []  # Store results for summary table
            
            for i, file_path in enumerate(audio_files):
                if self.should_stop:
                    self.logger.info("Processing stopped by user")
                    break
                    
                try:
                    self.logger.info(f">>> Processing file {i+1}/{total_files}: {os.path.basename(file_path)}")

                    def stage_progress(stage_index, stage_count):
                        progress = int(((i + (stage_index / stage_count)) / total_files) * 100)
                        self.progress_signal.emit(min(100, progress))
                    
                    # Process single file
                    result = self.process_single_file(file_path, progress_callback=stage_progress)
                    
                    if result is None:
                        self.logger.error(f"Failed to analyze {os.path.basename(file_path)} - got None result")
                        failed_files += 1
                        file_results.append((os.path.basename(file_path), "FAIL"))
                        continue
                    
                    overall_color = result.get('overall_color')
                    if result.get('overall_pass', False):
                        passed_files += 1
                        status = "PASS (YELLOW)" if overall_color == "yellow" else "PASS"
                        file_results.append((os.path.basename(file_path), status))
                    else:
                        failed_files += 1
                        status = "FAIL"
                        # Get list of failed tests for display
                        failed_tests = result.get('failed_tests', [])
                        if failed_tests:
                            failure_reason = f"FAIL - ({', '.join(failed_tests)})"
                        else:
                            failure_reason = "FAIL"
                        file_results.append((os.path.basename(file_path), failure_reason))
                    self.log_file_result(file_path, result, status)
                    self.file_result_signal.emit(result)
                    
                except Exception as e:
                    self.logger.error(f"Error processing {os.path.basename(file_path)}: {str(e)}")
                    self.logger.error(f"Traceback: {traceback.format_exc()}")
                    failed_files += 1
                    file_results.append((os.path.basename(file_path), "FAIL"))
                    
            # Final summary
            self.progress_signal.emit(100)
            self.logger.info("")
            self.logger.info("*" * 80)
            self.logger.info("BATCH ANALYSIS SUMMARY")
            self.logger.info("*" * 80)
            self.logger.info(f"Session completed successfully")
            if input_files:
                self.logger.info("Folder processed: (selected files)")
            else:
                self.logger.info(f"Folder processed: {input_folder}")
            self.logger.info("")
            self.logger.info("RESULTS:")
            self.logger.info("-" * 40)
            self.logger.info(f"Total files processed: {total_files}")
            self.logger.info(f"Files passed: {passed_files}")
            self.logger.info(f"Files failed: {failed_files}")
            if total_files > 0:
                self.logger.info(f"Success rate: {(passed_files/total_files)*100:.1f}%")
            self.logger.info("")
            
            # Add summary table
            if file_results:
                self.logger.info("DETAILED FILE RESULTS:")
                self.logger.info("-" * 80)
                self.logger.info(f"{'FILENAME':<35} {'STATUS':<45}")
                self.logger.info("-" * 80)
                for filename, status in file_results:
                    # Truncate long filenames but keep extension
                    display_name = filename
                    if len(filename) > 35:
                        name, ext = os.path.splitext(filename)
                        display_name = name[:31] + "..." + ext
                    self.logger.info(f"{display_name:<35} {status:<45}")
                self.logger.info("-" * 80)
                self.logger.info("")
            
            self.logger.info("SESSION COMPLETE")
            self.logger.info("*" * 80)
            
        except Exception as e:
            self.logger.error(f"Critical error during processing: {str(e)}")
        finally:
            self.finished_signal.emit()
            
    def find_audio_files(self, folder_path):
        """Find all supported audio files in the folder"""
        audio_files = []
        
        for format_ext in self.supported_formats:
            pattern = os.path.join(folder_path, f"*{format_ext}")
            files = glob.glob(pattern, recursive=False)
            audio_files.extend(files)
            
        return sorted(audio_files)

    def _ordered_metric_keys(self):
        if self.thresholds:
            return list(self.thresholds.get('metrics', {}).keys())
        return []

    def _get_metric_unit(self, key):
        if self.thresholds:
            return self.thresholds.get('metrics', {}).get(key, {}).get('unit', '')
        return ''

    def _format_metric_value(self, value, unit):
        if value is None:
            return ""
        if unit == "Hz":
            return f"{value:.0f}"
        if unit == "%":
            return f"{value:.2f}"
        if isinstance(value, (int, float, np.floating)):
            return f"{value:.2f}"
        return str(value)
        
    def process_single_file(self, file_path, progress_callback=None):
        """Process a single audio file and return quality metrics"""
        filename = os.path.basename(file_path)
        self.logger.info(f">>> Processing file: {filename}")
        
        try:
            # Load audio file
            waveform, sample_rate = torchaudio.load(file_path)
            
            # Convert to mono if stereo
            if waveform.shape[0] > 1:
                waveform = torch.mean(waveform, dim=0, keepdim=True)
                
            # Convert to numpy for analysis
            audio_data = waveform.numpy().squeeze()
            
            return self.pipeline.analyze(
                audio_data,
                sample_rate,
                filename=filename,
                progress_callback=progress_callback,
            )
            
        except Exception as e:
            self.logger.error(f"Error analyzing {filename}: {str(e)}")
            self.logger.error(f"Detailed error: {traceback.format_exc()}")
            # Return default failed result
            return {
                'filename': filename,
                'sample_rate': 0,
                'duration': 0,
                'amplitude_score': 0.0,
                'reverb_score': 0.0,
                'frequency_score': 0.0,
                'noise_score': 0.0,
                'overall_confidence': 0.0,
                'ratings': {},
                'overall_color': None,
                'overall_reason': None,
                'overall_acceptable': None,
                'overall_pass': False,
                'flags': []
            }
            
    def log_file_result(self, file_path, result, status):
        """Log the analysis result for a single file"""
        filename = os.path.basename(file_path)
        
        # File header with clear separation
        self.logger.info("=" * 80)
        self.logger.info(f"ANALYSIS REPORT: {filename}")
        self.logger.info("=" * 80)
        
        # Basic file information
        self.logger.info(f"File Path: {file_path}")
        self.logger.info(f"Duration: {result['duration']:.2f} seconds")
        self.logger.info(f"Sample Rate: {result['sample_rate']} Hz")
        self.logger.info("")
        
        ratings = result.get('ratings', {})
        if ratings:
            self.logger.info("QUALITY METRICS (RYG):")
            self.logger.info("-" * 50)
            metric_order = self._ordered_metric_keys()
            if not metric_order:
                metric_order = list(ratings.keys())
            for key in metric_order:
                rating = ratings.get(key)
                if not rating:
                    continue
                label = rating.get('label', key)
                color = rating.get('color', '').upper()
                value = rating.get('value')
                unit = self._get_metric_unit(key)
                value_text = self._format_metric_value(value, unit)
                if value_text:
                    value_part = f"{value_text} {unit}".strip()
                    line = f"  {label}: {value_part} -> {color}"
                else:
                    line = f"  {label}: -> {color}"
                message = rating.get('message')
                reason = rating.get('reason')
                if rating.get('color') in ('yellow', 'red'):
                    detail = message or reason
                    if detail:
                        line = f"{line} ({detail})"
                self.logger.info(line)
            self.logger.info("")

        # Legacy scores for reference
        self.logger.info("LEGACY SCORES:")
        self.logger.info("-" * 50)
        if self.config['amplitude']['enabled']:
            self.logger.info(f"Amplitude Score: {result['amplitude_score']:.3f}")
        if self.config['reverb']['enabled']:
            self.logger.info(f"Reverb Score: {result['reverb_score']:.3f}")
        if self.config['frequency']['enabled']:
            self.logger.info(f"Frequency Score: {result['frequency_score']:.3f}")
        if self.config['noise']['enabled']:
            self.logger.info(f"Noise Score: {result['noise_score']:.3f}")
        self.logger.info("")
        
        # Overall results
        self.logger.info("OVERALL RESULT:")
        self.logger.info("-" * 50)
        overall_color = result.get('overall_color', '').upper()
        overall_reason = result.get('overall_reason', '')
        if overall_color:
            self.logger.info(f"Overall Rating: {overall_color}")
            if overall_reason:
                self.logger.info(f"Reason: {overall_reason}")
            self.logger.info(f"Acceptable: {result.get('overall_acceptable', False)}")
        flags = result.get('flags', [])
        if flags:
            self.logger.info(f"Flags: {', '.join(flags)}")
        self.logger.info(f"Legacy Confidence Score: {result['overall_confidence']:.3f}")
        self.logger.info(f"Legacy Threshold: {self.config['confidence_threshold']:.2f}")
        
        # Final status with detailed information
        if status.startswith("PASS"):
            self.logger.info(f"FINAL STATUS: *** {status} *** (Overall {overall_color or 'UNKNOWN'})")
        else:
            failed_tests = result.get('failed_tests', [])
            if failed_tests:
                failed_list = ', '.join(failed_tests)
                self.logger.info(f"FINAL STATUS: *** {status} *** (Failed: {failed_list})")
            else:
                self.logger.info(f"FINAL STATUS: *** {status} *** (File below quality threshold)")
            
        self.logger.info("")
        self.logger.info("END OF REPORT")
        self.logger.info("=" * 80)
        self.logger.info("")
        
    def stop(self):
        """Stop the processing"""
        self.should_stop = True
