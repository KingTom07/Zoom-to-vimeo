import vimeo
from pathlib import Path
from config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


class VimeoClient:
    """Vimeo API client using PyVimeo for TUS resumable uploads."""

    def __init__(self):
        self.client = vimeo.VimeoClient(token=settings.VIMEO_ACCESS_TOKEN)

    def upload_video(self, file_path: Path, title: str, description: str,
                     privacy: str = None) -> dict:
        """
        Upload a video to Vimeo using TUS resumable upload.

        Returns dict with keys: video_uri, video_url
        """
        privacy_view = privacy or settings.VIMEO_DEFAULT_PRIVACY

        logger.info(f"Uploading to Vimeo: {title} ({file_path.name})")

        video_uri = self.client.upload(
            str(file_path),
            data={
                "name": title,
                "description": description,
                "privacy": {"view": privacy_view},
            },
        )

        # video_uri is like "/videos/123456789"
        video_id = video_uri.rsplit("/", 1)[-1]
        video_url = f"https://vimeo.com/{video_id}"

        logger.info(f"Vimeo upload complete: {video_url}")
        return {"video_uri": video_uri, "video_url": video_url}

    def verify_connection(self) -> bool:
        """Test the Vimeo API connection by fetching the authenticated user."""
        try:
            resp = self.client.get("/me")
            if resp.status_code == 200:
                user = resp.json()
                logger.info(f"Vimeo connected as: {user.get('name', 'Unknown')}")
                return True
            else:
                logger.warning(f"Vimeo auth failed: {resp.status_code}")
                return False
        except Exception as e:
            logger.warning(f"Vimeo connection failed: {e}")
            return False
