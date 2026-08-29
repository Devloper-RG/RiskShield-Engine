"""Standalone test script to diagnose Gemini API Key and Model Rate Limits.

Executes direct REST calls to Gemini models using the google-genai SDK
to isolate whether 429 errors stem from API project daily/RPM quotas or pipeline code.
"""

import os
import sys
import time
from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError, ClientError

# Load environment variables from .env
load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

if not API_KEY:
    print("ERROR: GEMINI_API_KEY or GOOGLE_API_KEY is not set in environment or .env file.")
    sys.exit(1)

print(f"Loaded API Key: {API_KEY[:8]}...{API_KEY[-4:]}")
client = genai.Client(api_key=API_KEY)

MODELS_TO_TEST = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-3.5-flash",
]

print("\n=======================================================")
print("          GEMINI MODEL DIAGNOSTIC TEST RUNNER")
print("=======================================================\n")

for model in MODELS_TO_TEST:
    print(f"Testing model: '{model}'...")
    start_time = time.time()
    try:
        response = client.models.generate_content(
            model=model,
            contents="Respond with 'OK' and the current model name.",
        )
        elapsed = time.time() - start_time
        print(f"  [SUCCESS] Response in {elapsed:.2f}s:")
        print(f"  -> Output: {response.text.strip()}\n")
    except ClientError as err:
        elapsed = time.time() - start_time
        print(f"  [CLIENT ERROR 429/400] Response in {elapsed:.2f}s:")
        print(f"  -> Error Code: {err.code}")
        print(f"  -> Error Message: {err.message}\n")
    except APIError as err:
        elapsed = time.time() - start_time
        print(f"  [API ERROR] Response in {elapsed:.2f}s:")
        print(f"  -> Details: {err}\n")
    except Exception as err:
        elapsed = time.time() - start_time
        print(f"  [UNEXPECTED ERROR] Response in {elapsed:.2f}s:")
        print(f"  -> Error: {type(err).__name__}: {err}\n")

    # Brief delay between diagnostic calls
    time.sleep(2)

print("=======================================================")
print("Diagnostic test run completed.")
print("=======================================================")
