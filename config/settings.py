import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# --- Zoom Server-to-Server OAuth ---
ZOOM_ACCOUNT_ID = os.getenv("ZOOM_ACCOUNT_ID")
ZOOM_CLIENT_ID = os.getenv("ZOOM_CLIENT_ID")
ZOOM_CLIENT_SECRET = os.getenv("ZOOM_CLIENT_SECRET")

# --- SharePoint / Microsoft Graph ---
AZURE_TENANT_ID = os.getenv("AZURE_TENANT_ID")
AZURE_CLIENT_ID = os.getenv("AZURE_CLIENT_ID")
AZURE_CLIENT_SECRET = os.getenv("AZURE_CLIENT_SECRET")
SHAREPOINT_HOST = os.getenv("SHAREPOINT_HOST")
SHAREPOINT_SITE_NAME = os.getenv("SHAREPOINT_SITE_NAME")
SHAREPOINT_FOLDER_PATH = os.getenv("SHAREPOINT_FOLDER_PATH", "General/Zoom Recordings")
GRAPH_API_ENDPOINT = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPES = ["https://graph.microsoft.com/.default"]

# --- Vimeo ---
VIMEO_ACCESS_TOKEN = os.getenv("VIMEO_ACCESS_TOKEN")
VIMEO_DEFAULT_PRIVACY = os.getenv("VIMEO_DEFAULT_PRIVACY", "anybody")

# --- Templates ---
VIMEO_TITLE_TEMPLATE = os.getenv("VIMEO_TITLE_TEMPLATE", "{filename}")
VIMEO_DESCRIPTION_TEMPLATE = os.getenv(
    "VIMEO_DESCRIPTION_TEMPLATE",
    "Step8up Training - {filename}\n\nRecorded on {date}"
)

# --- Paths ---
PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMP_DIR = PROJECT_ROOT / "temp"
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
PROCESSED_FILES_PATH = DATA_DIR / "processed_files.json"

# Ensure directories exist
TEMP_DIR.mkdir(exist_ok=True)
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)
