"""
One-time setup script for Step8up Automation.

Run this interactively to:
  1. Test Zoom connection (Server-to-Server OAuth)
  2. Test SharePoint connection (Azure AD)
  3. Test Vimeo connection (personal access token)

Usage:
    python setup_auth.py
"""
from clients.zoom_client import ZoomClient
from clients.sharepoint_client import SharePointClient
from clients.vimeo_client import VimeoClient
from utils.logger import get_logger

logger = get_logger("setup")


def main():
    print("=" * 60)
    print("  Step8up Automation - Authentication Setup")
    print("=" * 60)

    # Test Zoom
    print("\n[1/3] Testing Zoom connection...")
    try:
        zoom = ZoomClient()
        if zoom.verify_connection():
            print("  SUCCESS: Zoom API connected.")
        else:
            print("  FAILED: Could not authenticate with Zoom.")
            print("  Check ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID, ZOOM_CLIENT_SECRET in .env")
    except Exception as e:
        print(f"  FAILED: {e}")
        print("  Check ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID, ZOOM_CLIENT_SECRET in .env")

    # Test SharePoint
    print("\n[2/3] Testing SharePoint connection...")
    try:
        sp = SharePointClient()
        sp._get_site_id()
        print("  SUCCESS: SharePoint connected.")
    except Exception as e:
        print(f"  FAILED: {e}")
        print("  Check AZURE_TENANT_ID, AZURE_CLIENT_ID, AZURE_CLIENT_SECRET in .env")

    # Test Vimeo
    print("\n[3/3] Testing Vimeo connection...")
    try:
        vim = VimeoClient()
        if vim.verify_connection():
            print("  SUCCESS: Vimeo API connected.")
        else:
            print("  FAILED: Check VIMEO_ACCESS_TOKEN in .env")
    except Exception as e:
        print(f"  FAILED: {e}")
        print("  Check VIMEO_ACCESS_TOKEN in .env")

    print("\n" + "=" * 60)
    print("  Setup complete. Review any failures above.")
    print("=" * 60)


if __name__ == "__main__":
    main()
