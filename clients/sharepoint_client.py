import msal
import requests
from pathlib import Path
from config import settings
from utils.logger import get_logger
from utils.retry import retry_with_backoff

logger = get_logger(__name__)


class SharePointClient:
    def __init__(self):
        self.app = msal.ConfidentialClientApplication(
            client_id=settings.AZURE_CLIENT_ID,
            client_credential=settings.AZURE_CLIENT_SECRET,
            authority=f"https://login.microsoftonline.com/{settings.AZURE_TENANT_ID}",
        )
        self._access_token = None
        self._site_id = None
        self._drive_id = None

    def _get_token(self) -> str:
        """Acquire an access token via client credentials flow."""
        result = self.app.acquire_token_for_client(scopes=settings.GRAPH_SCOPES)
        if "access_token" not in result:
            raise RuntimeError(
                f"Failed to acquire token: {result.get('error_description', result)}"
            )
        self._access_token = result["access_token"]
        return self._access_token

    def _headers(self) -> dict:
        """Return authorization headers, refreshing token if needed."""
        if not self._access_token:
            self._get_token()
        return {"Authorization": f"Bearer {self._access_token}"}

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def _get_site_id(self) -> str:
        """Resolve the SharePoint site ID from host + site name."""
        if self._site_id:
            return self._site_id
        url = (
            f"{settings.GRAPH_API_ENDPOINT}/sites/"
            f"{settings.SHAREPOINT_HOST}:/sites/{settings.SHAREPOINT_SITE_NAME}"
        )
        resp = requests.get(url, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        self._site_id = resp.json()["id"]
        logger.debug(f"Resolved site ID: {self._site_id}")
        return self._site_id

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def _get_drive_id(self) -> str:
        """Get the default document library drive ID for the site."""
        if self._drive_id:
            return self._drive_id
        site_id = self._get_site_id()
        url = f"{settings.GRAPH_API_ENDPOINT}/sites/{site_id}/drive"
        resp = requests.get(url, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        self._drive_id = resp.json()["id"]
        logger.debug(f"Resolved drive ID: {self._drive_id}")
        return self._drive_id

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def list_mp4_files(self) -> list[dict]:
        """
        List all .mp4 files in the configured SharePoint folder.

        Returns a list of dicts with keys:
          id, name, size, created_datetime, last_modified_datetime, download_url
        """
        drive_id = self._get_drive_id()
        folder_path = settings.SHAREPOINT_FOLDER_PATH.replace("\\", "/")
        url = (
            f"{settings.GRAPH_API_ENDPOINT}/drives/{drive_id}"
            f"/root:/{folder_path}:/children"
        )

        all_files = []
        while url:
            resp = requests.get(url, headers=self._headers(), timeout=30)
            resp.raise_for_status()
            data = resp.json()

            for item in data.get("value", []):
                if item.get("name", "").lower().endswith(".mp4") and "file" in item:
                    all_files.append({
                        "id": item["id"],
                        "name": item["name"],
                        "size": item.get("size", 0),
                        "created_datetime": item.get("createdDateTime", ""),
                        "last_modified_datetime": item.get("lastModifiedDateTime", ""),
                        "download_url": item.get("@microsoft.graph.downloadUrl", ""),
                    })

            # Handle pagination
            url = data.get("@odata.nextLink")

        logger.info(f"Found {len(all_files)} .mp4 file(s) in SharePoint folder.")
        return all_files

    def download_file(self, file_info: dict) -> Path:
        """
        Download a file from SharePoint to the local temp directory.
        Streams in 8 MB chunks to handle large video files.
        Returns the local Path to the downloaded file.
        """
        download_url = file_info["download_url"]
        headers = {}

        if not download_url:
            drive_id = self._get_drive_id()
            download_url = (
                f"{settings.GRAPH_API_ENDPOINT}/drives/{drive_id}"
                f"/items/{file_info['id']}/content"
            )
            headers = self._headers()

        local_path = settings.TEMP_DIR / file_info["name"]
        logger.info(f"Downloading '{file_info['name']}' ({file_info['size']} bytes)...")

        with requests.get(download_url, headers=headers, stream=True, timeout=600) as resp:
            resp.raise_for_status()
            with open(local_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=8 * 1024 * 1024):
                    f.write(chunk)

        logger.info(f"Downloaded '{file_info['name']}' to {local_path}")
        return local_path

    def upload_file(self, local_path: Path, filename: str) -> dict:
        """
        Upload a file to the configured SharePoint folder.

        Uses a resumable upload session for files > 4 MB (typical for
        training recordings at 300 MB - 2 GB).

        Returns the uploaded item metadata from the Graph API.
        """
        drive_id = self._get_drive_id()
        folder_path = settings.SHAREPOINT_FOLDER_PATH.replace("\\", "/")
        file_size = local_path.stat().st_size

        if file_size <= 4 * 1024 * 1024:
            # Simple upload for small files
            return self._upload_small(drive_id, folder_path, local_path, filename)
        else:
            # Resumable upload session for large files
            return self._upload_large(drive_id, folder_path, local_path, filename, file_size)

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def _upload_small(self, drive_id: str, folder_path: str,
                      local_path: Path, filename: str) -> dict:
        """PUT upload for files <= 4 MB."""
        url = (
            f"{settings.GRAPH_API_ENDPOINT}/drives/{drive_id}"
            f"/root:/{folder_path}/{filename}:/content"
        )
        headers = {**self._headers(), "Content-Type": "application/octet-stream"}

        with open(local_path, "rb") as f:
            resp = requests.put(url, headers=headers, data=f, timeout=120)
        resp.raise_for_status()

        logger.info(f"Uploaded to SharePoint (simple): {filename}")
        return resp.json()

    def _upload_large(self, drive_id: str, folder_path: str,
                      local_path: Path, filename: str, file_size: int) -> dict:
        """Resumable upload session for files > 4 MB."""
        # Create upload session
        session_url = (
            f"{settings.GRAPH_API_ENDPOINT}/drives/{drive_id}"
            f"/root:/{folder_path}/{filename}:/createUploadSession"
        )
        headers = {**self._headers(), "Content-Type": "application/json"}
        body = {"item": {"@microsoft.graph.conflictBehavior": "rename"}}

        resp = requests.post(session_url, headers=headers, json=body, timeout=30)
        resp.raise_for_status()
        upload_url = resp.json()["uploadUrl"]

        # Upload in 10 MB chunks
        chunk_size = 10 * 1024 * 1024
        result = None

        with open(local_path, "rb") as f:
            offset = 0
            while offset < file_size:
                chunk_data = f.read(chunk_size)
                chunk_end = offset + len(chunk_data) - 1
                content_range = f"bytes {offset}-{chunk_end}/{file_size}"

                chunk_headers = {
                    "Content-Length": str(len(chunk_data)),
                    "Content-Range": content_range,
                }

                chunk_resp = requests.put(
                    upload_url, headers=chunk_headers, data=chunk_data, timeout=300,
                )
                chunk_resp.raise_for_status()

                offset += len(chunk_data)
                progress = int(offset / file_size * 100)
                logger.info(f"SharePoint upload progress: {progress}%")

                # Final chunk returns the completed item
                if chunk_resp.status_code in (200, 201):
                    result = chunk_resp.json()

        logger.info(f"Uploaded to SharePoint (resumable): {filename}")
        return result or {}

    @retry_with_backoff(max_retries=3, retriable_exceptions=(requests.RequestException,))
    def rename_file(self, file_info: dict, new_name: str) -> dict:
        """
        Rename a file in SharePoint.

        Args:
            file_info: dict with 'id' key (the driveItem ID)
            new_name: new filename including extension (e.g. 'SBC-Jan-13-1.mp4')

        Returns the updated item metadata from the Graph API.
        Requires Files.ReadWrite.All permission on the Azure AD app.
        """
        drive_id = self._get_drive_id()
        url = (
            f"{settings.GRAPH_API_ENDPOINT}/drives/{drive_id}"
            f"/items/{file_info['id']}"
        )
        headers = {**self._headers(), "Content-Type": "application/json"}
        body = {"name": new_name}

        resp = requests.patch(url, headers=headers, json=body, timeout=30)
        resp.raise_for_status()

        result = resp.json()
        logger.info(
            f"Renamed in SharePoint: '{file_info['name']}' -> '{new_name}'"
        )
        return result
