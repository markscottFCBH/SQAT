#!/usr/bin/env python3
"""
Test script for Audio Quality Analyzer API
Tests the container with audio files from the project
"""

import requests
import json
import os
import sys
import time

API_BASE_URL = "http://localhost:5000"

def test_health():
    """Test health check endpoint"""
    print("=" * 60)
    print("Testing API Health Check...")
    print("=" * 60)
    try:
        response = requests.get(f"{API_BASE_URL}/api/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"✓ API is healthy: {data['status']}")
            print(f"  Service: {data['service']}")
            print(f"  Version: {data['version']}")
            return True
        else:
            print(f"✗ Health check failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("✗ Cannot connect to API. Is the container running?")
        print("  Start with: docker-compose up")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def test_upload_file(file_path):
    """Test uploading and processing a single file"""
    print("\n" + "=" * 60)
    print(f"Testing File Upload: {os.path.basename(file_path)}")
    print("=" * 60)
    
    if not os.path.exists(file_path):
        print(f"✗ File not found: {file_path}")
        return False
    
    try:
        with open(file_path, 'rb') as f:
            files = {'file': (os.path.basename(file_path), f, 'audio/wav')}
            print(f"Uploading {os.path.basename(file_path)}...")
            response = requests.post(
                f"{API_BASE_URL}/api/upload",
                files=files,
                timeout=300  # 5 minutes for processing
            )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                result = data['result']
                print(f"✓ File processed successfully!")
                print(f"\nResults:")
                print(f"  Filename: {result['filename']}")
                print(f"  Duration: {result['duration']:.2f} seconds")
                print(f"  Sample Rate: {result['sample_rate']} Hz")
                print(f"\nQuality Scores:")
                print(f"  Amplitude: {result.get('amplitude_score', 0):.3f}")
                print(f"  Reverb: {result.get('reverb_score', 0):.3f}")
                print(f"  Frequency: {result.get('frequency_score', 0):.3f}")
                print(f"  Noise: {result.get('noise_score', 0):.3f}")
                print(f"\nOverall:")
                print(f"  Confidence: {result['overall_confidence']:.3f}")
                print(f"  Status: {'PASS ✓' if result['overall_pass'] else 'FAIL ✗'}")
                
                if result.get('passed_tests'):
                    print(f"  Passed Tests: {', '.join(result['passed_tests'])}")
                if result.get('failed_tests'):
                    print(f"  Failed Tests: {', '.join(result['failed_tests'])}")
                
                return True
            else:
                print(f"✗ Processing failed: {data.get('error', 'Unknown error')}")
                return False
        else:
            print(f"✗ Upload failed: {response.status_code}")
            print(f"  Response: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_list_results():
    """Test listing results"""
    print("\n" + "=" * 60)
    print("Testing Results List...")
    print("=" * 60)
    try:
        response = requests.get(f"{API_BASE_URL}/api/results", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                results = data.get('results', [])
                print(f"✓ Found {len(results)} result file(s)")
                for r in results[:5]:  # Show first 5
                    size_kb = r['size'] / 1024
                    print(f"  - {r['filename']} ({size_kb:.1f} KB)")
                return True
            else:
                print(f"✗ Failed to list results")
                return False
        else:
            print(f"✗ Request failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("Audio Quality Analyzer - API Test Suite")
    print("=" * 60)
    
    # Test 1: Health check
    if not test_health():
        print("\n✗ Health check failed. Please ensure the container is running.")
        sys.exit(1)
    
    # Wait a moment for API to be fully ready
    time.sleep(2)
    
    # Test 2: Upload test file
    test_file = "Karitiana, Ruth 1.wav"
    if os.path.exists(test_file):
        test_upload_file(test_file)
    else:
        print(f"\n⚠ Test file not found: {test_file}")
        print("  Skipping upload test")
    
    # Test 3: List results
    test_list_results()
    
    print("\n" + "=" * 60)
    print("Test Suite Complete")
    print("=" * 60)

if __name__ == "__main__":
    main()
