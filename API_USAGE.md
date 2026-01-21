# Sound Quality Assessment Tool v1 - API Usage Guide

## Overview

The Sound Quality Assessment Tool v1 includes a REST API server that allows you to upload and process audio files programmatically. The API runs on port 5000 and is accessible even without connecting to the VNC GUI.

## Quick Start

1. **Start the container:**
   ```bash
   docker-compose up --build
   ```

2. **Access the web interface:**
   - Open http://localhost:5000 in your browser
   - Drag and drop files or use the file browser
   - Configure analysis settings (optional)
   - Click "Upload & Process"

## API Endpoints

### Health Check
```bash
GET /api/health
```
Returns the API status and version.

**Response:**
```json
{
  "status": "healthy",
  "service": "Sound Quality Assessment Tool API",
  "version": "1.0.0"
}
```

### Upload Single File
```bash
POST /api/upload
Content-Type: multipart/form-data
```

**Parameters:**
- `file` (required): Audio file to upload
- `config` (optional): JSON string with custom analysis configuration

**Example:**
```bash
curl -X POST http://localhost:5000/api/upload \
  -F "file=@audio.wav"
```

**Response:**
```json
{
  "success": true,
  "filename": "audio.wav",
  "result": {
    "filename": "audio.wav",
    "sample_rate": 44100,
    "duration": 120.5,
    "amplitude_score": 0.85,
    "reverb_score": 0.72,
    "frequency_score": 0.78,
    "noise_score": 0.91,
    "overall_color": "GREEN",
    "overall_reason": "families: weighted 0.96 (green)",
    "overall_acceptable": true,
    "overall_pass": true,
    "family_ratings": {
      "Amplitude": "GREEN",
      "Noise": "GREEN",
      "Reverb": "GREEN",
      "Speech Clarity": "GREEN",
      "Frequency": "GREEN",
      "Mic Drive": "GREEN"
    },
    "ratings": [
      {
        "key": "lufs",
        "label": "Loudness (Integrated LUFS)",
        "value": "-23.0 LUFS",
        "color": "GREEN",
        "reason": "value -23.0 in target range",
        "message": ""
      }
    ],
    "flags": []
  },
  "result_file": "/app/output/audio_result.json"
}
```
When normalization is enabled, the response also includes `normalized_measurements`, `normalized_ratings`, `normalized_overall_color`, `normalized_overall_reason`, and `normalized_overall_acceptable`.

### Upload Multiple Files
```bash
POST /api/upload-batch
Content-Type: multipart/form-data
```

**Parameters:**
- `files` (required): Multiple audio files
- `config` (optional): JSON string with custom analysis configuration

**Example:**
```bash
curl -X POST http://localhost:5000/api/upload-batch \
  -F "files=@file1.wav" \
  -F "files=@file2.wav" \
  -F "files=@file3.mp3"
```

**Response:**
```json
{
  "success": true,
  "total_files": 3,
  "results": [
    {
      "filename": "file1.wav",
      "success": true,
      "result": { ... }
    },
    {
      "filename": "file2.wav",
      "success": true,
      "result": { ... }
    }
  ]
}
```

### Process Folder
```bash
POST /api/process-folder
Content-Type: application/json
```

**Request Body:**
```json
{
  "folder_path": "/app/audio_files",
  "config": {
    "confidence_threshold": 0.7,
    "amplitude": { "enabled": true, ... },
    ...
  }
}
```

**Example:**
```bash
curl -X POST http://localhost:5000/api/process-folder \
  -H "Content-Type: application/json" \
  -d '{"folder_path": "/app/audio_files"}'
```

### List Results
```bash
GET /api/results
```

Returns a list of all result files.

**Response:**
```json
{
  "success": true,
  "results": [
    {
      "filename": "audio_result.json",
      "size": 2048,
      "modified": 1234567890.0
    }
  ]
}
```

### Get Result File
```bash
GET /api/results/<filename>
```

Downloads a specific result JSON file.

## Custom Configuration

You can customize the analysis parameters by providing a `config` parameter:

```json
{
  "confidence_threshold": 0.7,
  "thresholds_yaml_path": "/app/quality_thresholds.yml",
  "normalized_noise_lufs_threshold": -30.0,
  "amplitude": {
    "enabled": true,
    "min_db": -60,
    "max_db": -3,
    "target_lufs": -23
  },
  "reverb": {
    "enabled": true,
    "rt60_threshold": 1.0,
    "rt60_analysis": true,
    "reverb_ratio_analysis": true,
    "spectral_clarity_analysis": true
  },
  "frequency": {
    "enabled": true,
    "low_cutoff": 80,
    "high_cutoff": 15000
  },
  "noise": {
    "enabled": true,
    "snr_threshold": 20
  },
  "clarity": {
    "enabled": true
  },
  "internal_mic": {
    "enabled": true
  }
}
```

## Python Example

```python
import requests

# Upload a file
with open('audio.wav', 'rb') as f:
    response = requests.post(
        'http://localhost:5000/api/upload',
        files={'file': f}
    )
    result = response.json()
    print(f"Overall: {result['result']['overall_color']}")
    print(f"Acceptable: {result['result']['overall_acceptable']}")
```

## JavaScript Example

```javascript
const formData = new FormData();
formData.append('file', fileInput.files[0]);

fetch('http://localhost:5000/api/upload', {
    method: 'POST',
    body: formData
})
.then(response => response.json())
.then(data => {
    console.log('Result:', data.result);
    console.log('Overall:', data.result.overall_color);
    console.log('Acceptable:', data.result.overall_acceptable);
});
```

## Supported Formats

- WAV (.wav)
- MP3 (.mp3)
- FLAC (.flac)
- AAC (.aac)
- OGG (.ogg)
- M4A (.m4a)
- Opus (.opus)

## Error Handling

All endpoints return appropriate HTTP status codes:
- `200` - Success
- `400` - Bad request (missing parameters, invalid file type)
- `404` - Not found (folder doesn't exist)
- `500` - Server error

Error responses include an `error` field:
```json
{
  "success": false,
  "error": "Error message here"
}
```

## File Storage

- **Uploaded files**: Stored in `/app/uploads` (not persisted by default)
- **Results**: Saved to `/app/output` (mounted as `./output` on host)
- Result files are named: `<original_filename>_result.json`

## Notes

- The API server runs alongside the GUI application
- Files uploaded via API are processed immediately
- Results are returned in JSON format
- Large files may take time to process
- The API is thread-safe and can handle multiple concurrent requests
