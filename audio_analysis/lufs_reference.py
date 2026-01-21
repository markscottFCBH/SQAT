"""
LUFS (Loudness Units relative to Full Scale) Reference Guide
Professional audio loudness measurement standard ITU-R BS.1770

LUFS provides more accurate loudness perception than peak/RMS measurements.
It uses perceptual weighting and gating to match human hearing.
"""

LUFS_STANDARDS = {
    "Broadcast TV": {
        "target": -23,
        "tolerance": "±1 LU",
        "description": "EBU R128 standard for European broadcasting"
    },
    
    "Streaming Services": {
        "spotify": -14,
        "youtube": -14,
        "apple_music": -16,
        "netflix": -27,
        "description": "Most streaming platforms normalize to these levels"
    },
    
    "Podcasts": {
        "target": -16,
        "range": "-16 to -20",
        "description": "Good balance of loudness and dynamics"
    },
    
    "Radio": {
        "target": -23,
        "peak_limit": -18,
        "description": "EBU R128 for radio broadcast"
    },
    
    "Film/Cinema": {
        "target": -31,
        "peak_limit": -18,
        "description": "THX and DCI standards for cinema"
    }
}

LUFS_INTERPRETATION = {
    "Above -10 LUFS": "TOO LOUD - Heavily compressed/limited",
    "-10 to -14 LUFS": "Very Loud - Streaming/commercial level", 
    "-14 to -16 LUFS": "Loud - Good for podcasts/music",
    "-16 to -23 LUFS": "Normal - Broadcasting standard",
    "-23 to -27 LUFS": "Moderate - Film/cinema level",
    "-27 to -35 LUFS": "Quiet - May need amplification",
    "Below -35 LUFS": "TOO QUIET - Likely recording issue"
}

RECOMMENDED_SETTINGS_BY_USE_CASE = {
    "speech_recording": {
        "target_lufs": -23,
        "acceptable_range": (-27, -16),
        "description": "Good for interviews, narration"
    },
    
    "podcast": {
        "target_lufs": -16,
        "acceptable_range": (-20, -14),
        "description": "Competitive with commercial content"
    },
    
    "music": {
        "target_lufs": -14,
        "acceptable_range": (-18, -12),
        "description": "Modern streaming standards"
    },
    
    "broadcast": {
        "target_lufs": -23,
        "acceptable_range": (-24, -22),
        "description": "EBU R128 compliance"
    }
}

def analyze_lufs_score(lufs_value):
    """Analyze LUFS value and provide recommendations"""
    if lufs_value > -10:
        return {
            "quality": "Poor",
            "issue": "Too loud/compressed",
            "recommendation": "Reduce gain or limiting"
        }
    elif -14 <= lufs_value <= -10:
        return {
            "quality": "Good",
            "issue": "Streaming level",
            "recommendation": "Good for music/commercial content"
        }
    elif -23 <= lufs_value < -14:
        return {
            "quality": "Excellent",
            "issue": "Broadcast standard",
            "recommendation": "Professional broadcast level"
        }
    elif -30 <= lufs_value < -23:
        return {
            "quality": "Good",
            "issue": "Slightly quiet",
            "recommendation": "Acceptable, may boost for some uses"
        }
    else:
        return {
            "quality": "Poor",
            "issue": "Too quiet",
            "recommendation": "Increase recording level or apply gain"
        }