"""
Deprecated settings stub for Sound Quality Assessment Tool v1.
This tool reads thresholds and user-facing messages from quality_thresholds.yml.
Update them via the UI or by editing the YAML directly.
"""

# Reference defaults for integrations or local overrides.
RECOMMENDED_SETTINGS = {
    "thresholds_yaml_path": "quality_thresholds.yml",
    "confidence_threshold": 0.7,
    "normalized_noise_lufs_threshold": -32.0,
}
