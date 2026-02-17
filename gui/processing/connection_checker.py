import threading
from utils.logger import get_logger

logger = get_logger(__name__)


class ConnectionChecker(threading.Thread):
    """Background thread that tests connectivity to all three services."""

    def __init__(self, message_queue):
        super().__init__(daemon=True)
        self.queue = message_queue

    def run(self):
        self._check_zoom()
        self._check_sharepoint()
        self._check_vimeo()

    def _check_zoom(self):
        try:
            from clients.zoom_client import ZoomClient
            zoom = ZoomClient()
            connected = zoom.verify_connection()
            self._post("zoom", connected)
        except Exception as e:
            logger.warning(f"Zoom connection failed: {e}")
            self._post("zoom", False)

    def _check_sharepoint(self):
        try:
            from clients.sharepoint_client import SharePointClient
            sp = SharePointClient()
            sp._get_site_id()
            self._post("sharepoint", True)
        except Exception as e:
            logger.warning(f"SharePoint connection failed: {e}")
            self._post("sharepoint", False)

    def _check_vimeo(self):
        try:
            from clients.vimeo_client import VimeoClient
            vim = VimeoClient()
            connected = vim.verify_connection()
            self._post("vimeo", connected)
        except Exception as e:
            logger.warning(f"Vimeo connection failed: {e}")
            self._post("vimeo", False)

    def _post(self, service: str, connected: bool):
        self.queue.put({
            "type": "connection_result",
            "service": service,
            "connected": connected,
        })
