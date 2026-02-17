import requests
from pathlib import Path
from datetime import datetime, timedelta
from config import settings
from utils.logger import get_logger
from utils.retry import retry_with_backoff

logger = get_logger(__name__)

ZOOM_OAUTH_URL = "https://zoom.us/oauth/token"
ZOOM_API_BASE = "https://api.zoom.us/v2"


class ZoomClient:
    """Zoom Cloud Recordings client using Server-to-Server OAuth."""

    def __init__(self):
        self._access_token = None

    def _get_token(self) -> str:
        """Acquire a Bearer token via Server-to-Server OAuth (account credentials)."""
        resp = requests.post(
            ZOOM_OAUTH_URL,
            params={"grant_type": "account_credentials", "account_id": settings.ZOOM_ACCOUNT_ID},
            auth=(settings.ZOOM_CLIENT_ID, settings.ZOOM_CLIENT_SECRET),
            timeout=30,
        )
        resp.raise_for_status()
        self._access_token = resp.json()["access_token"]
        return self._access_token

    def _headers(self) -> dict:
        if not self._access_token:
            self._get_token()
        return {"Authorization": f"Bearer {self._access_token}"}

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def get_latest_recording(self) -> dict | None:
        """
        Get the most recent .mp4 cloud recording.

        Returns a dict with keys:
            meeting_id, recording_id, topic, download_url, date, size, filename
        Or None if no recordings found.
        """
        # Search the last 30 days of recordings
        date_from = (datetime.utcnow() - timedelta(days=30)).strftime("%Y-%m-%d")
        date_to = datetime.utcnow().strftime("%Y-%m-%d")

        url = f"{ZOOM_API_BASE}/users/me/recordings"
        params = {"from": date_from, "to": date_to, "page_size": 30}

        resp = requests.get(url, headers=self._headers(), params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        meetings = data.get("meetings", [])
        if not meetings:
            logger.info("No cloud recordings found in Zoom.")
            return None

        # Sort meetings by start_time descending to get the most recent
        meetings.sort(key=lambda m: m.get("start_time", ""), reverse=True)

        # Find the first .mp4 recording file across meetings
        for meeting in meetings:
            recording_files = meeting.get("recording_files", [])
            for rf in recording_files:
                if rf.get("file_type", "").upper() == "MP4" and rf.get("status") == "completed":
                    recording = {
                        "meeting_id": str(meeting["id"]),
                        "recording_id": rf["id"],
                        "topic": meeting.get("topic", "Zoom Recording"),
                        "download_url": rf.get("download_url", ""),
                        "date": meeting.get("start_time", ""),
                        "size": rf.get("file_size", 0),
                        "filename": f"{meeting.get('topic', 'recording')}_{meeting.get('start_time', '')[:10]}.mp4",
                    }
                    logger.info(
                        f"Found latest recording: {recording['topic']} "
                        f"({recording['size'] / (1024*1024):.0f} MB)"
                    )
                    return recording

        logger.info("No completed .mp4 recordings found.")
        return None

    def download_recording(self, recording: dict) -> Path:
        """
        Download a Zoom cloud recording to the local temp directory.
        Streams in 8 MB chunks for large files.
        Returns the local Path to the downloaded file.
        """
        download_url = recording["download_url"]
        # Zoom download URLs require the access token as a query param
        params = {"access_token": self._access_token}

        local_path = settings.TEMP_DIR / recording["filename"]
        logger.info(f"Downloading from Zoom: {recording['topic']} ({recording['size']} bytes)...")

        with requests.get(download_url, params=params, stream=True, timeout=600) as resp:
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8 * 1024 * 1024):
                    f.write(chunk)

        logger.info(f"Downloaded to {local_path}")
        return local_path

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def delete_recording(self, meeting_id: str, recording_id: str):
        """Delete a specific recording file from Zoom Cloud."""
        url = f"{ZOOM_API_BASE}/meetings/{meeting_id}/recordings/{recording_id}"
        resp = requests.delete(url, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        logger.info(f"Deleted recording {recording_id} from Zoom Cloud.")

    def verify_connection(self) -> bool:
        """Test the Zoom API connection by fetching token."""
        try:
            self._get_token()
            return True
        except Exception as e:
            logger.warning(f"Zoom connection failed: {e}")
            return False
