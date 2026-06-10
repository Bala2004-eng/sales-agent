"""
scripts/generate_token.py
──────────────────────────
One-time script to generate Google OAuth token.json.
Run this ONCE locally before deploying to get the OAuth token,
then commit token.json to your deployment environment (NOT Git).

Usage:
    python scripts/generate_token.py

This opens a browser for Google OAuth consent.
After approval, token.json is saved to app/credentials/token.json.
"""
import os
import sys
import traceback

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app.services.calendar_service import _get_calendar_credentials
from app.core.config import settings

print("=" * 60)
print("Google OAuth Token Generator")
print("=" * 60)
print(f"\nCredentials file: {settings.GOOGLE_CREDENTIALS_FILE}")
print(f"Token output:     {settings.GOOGLE_TOKEN_FILE}")
print("\nThis will open your browser for OAuth consent.")
print("Grant access to Gmail and Google Calendar.\n")

try:
    creds = _get_calendar_credentials()
    print("\n[OK] SUCCESS! Token saved to:", settings.GOOGLE_TOKEN_FILE)
    print("\nNext steps:")
    print("  1. Copy token.json to your deployment environment")
    print("  2. Mount it as a volume in Docker or upload to Railway")
    print("  3. Never commit token.json to Git!")
except FileNotFoundError:
    print(f"\n[ERROR] credentials.json not found at {settings.GOOGLE_CREDENTIALS_FILE}")
    print("\nTo fix:")
    print("  1. Go to https://console.cloud.google.com")
    print("  2. APIs & Services → Credentials → Create OAuth 2.0 Client")
    print("  3. Download credentials.json")
    print(f"  4. Place it at: {settings.GOOGLE_CREDENTIALS_FILE}")
except Exception as e:
    print(f"\n[ERROR] Error: {e}")
    print("\nFull traceback:")
    traceback.print_exc()
