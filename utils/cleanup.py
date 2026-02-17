from pathlib import Path
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


def cleanup_temp_file(file_path: Path) -> bool:
    """Delete a single temp file. Returns True on success."""
    try:
        if file_path.exists():
            file_path.unlink()
            logger.info(f"Cleaned up temp file: {file_path.name}")
            return True
        return False
    except OSError as e:
        logger.warning(f"Failed to delete temp file {file_path}: {e}")
        return False


def cleanup_all_temp() -> None:
    """Remove all files from the temp directory."""
    for f in settings.TEMP_DIR.iterdir():
        if f.is_file():
            cleanup_temp_file(f)
