import json
from datetime import datetime
from pathlib import Path
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class ProcessedFileTracker:
    """
    Tracks processed files using a JSON file.

    States: partial_sharepoint → partial_vimeo → completed

    - partial_sharepoint: uploaded to SharePoint, not yet to Vimeo
    - partial_vimeo: uploaded to Vimeo, not yet deleted from Zoom
    - completed: fully done (uploaded to SP + Vimeo, deleted from Zoom)

    Also maintains a continuous counter for SBC naming.
    """

    def __init__(self, path: Path = None):
        self.path = path or settings.PROCESSED_FILES_PATH
        self._data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            with open(self.path, "r") as f:
                return json.load(f)
        return {"files": {}, "next_sbc_number": 1}

    def get_next_sbc_number(self) -> int:
        """Get the next SBC episode number (continuous across entire course)."""
        return self._data.get("next_sbc_number", 1)

    def increment_sbc_number(self):
        """Increment the SBC counter after a successful rename."""
        self._data["next_sbc_number"] = self.get_next_sbc_number() + 1
        self._save()

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self._data, f, indent=2, default=str)

    def is_processed(self, recording_id: str) -> bool:
        entry = self._data["files"].get(recording_id)
        return entry is not None and entry.get("status") == "completed"

    def is_partially_processed(self, recording_id: str) -> dict | None:
        """Check if a file was partially processed (SP done or Vimeo done)."""
        entry = self._data["files"].get(recording_id)
        if entry and entry.get("status") in ("partial_sharepoint", "partial_vimeo"):
            return entry
        return None

    def mark_sharepoint_uploaded(self, recording_id: str, filename: str,
                                 sbc_name: str = None):
        """Mark that a file has been uploaded to SharePoint (partial state)."""
        self._data["files"][recording_id] = {
            "filename": filename,
            "sbc_name": sbc_name,
            "processed_at": datetime.now().isoformat(),
            "vimeo_url": None,
            "status": "partial_sharepoint",
        }
        self._save()
        logger.debug(f"Tracked SharePoint upload for: {filename}")

    def mark_vimeo_uploaded(self, recording_id: str, vimeo_url: str):
        """Mark that a file has been uploaded to Vimeo (partial state)."""
        if recording_id in self._data["files"]:
            self._data["files"][recording_id].update({
                "vimeo_url": vimeo_url,
                "status": "partial_vimeo",
                "processed_at": datetime.now().isoformat(),
            })
            self._save()
            logger.debug(f"Tracked Vimeo upload for: {recording_id}")

    def mark_completed(self, recording_id: str):
        """Mark fully completed after Zoom deletion."""
        if recording_id in self._data["files"]:
            self._data["files"][recording_id].update({
                "status": "completed",
                "processed_at": datetime.now().isoformat(),
            })
            self._save()
            logger.debug(f"Marked completed: {recording_id}")

    def mark_failed(self, recording_id: str, filename: str, error: str):
        self._data["files"][recording_id] = {
            "filename": filename,
            "processed_at": datetime.now().isoformat(),
            "status": "failed",
            "error": error,
        }
        self._save()
        logger.debug(f"Marked failed: {filename}")

    def get_all_processed(self) -> dict:
        return self._data["files"]
