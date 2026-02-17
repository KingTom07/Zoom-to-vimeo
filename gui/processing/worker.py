import threading
from clients.zoom_client import ZoomClient
from clients.sharepoint_client import SharePointClient
from clients.vimeo_client import VimeoClient
from pipeline.tracker import ProcessedFileTracker
from templates.video_metadata import build_video_metadata
from utils.logger import get_logger
from utils.cleanup import cleanup_temp_file

logger = get_logger(__name__)


class RefreshWorker(threading.Thread):
    """Background thread that fetches the latest recording from Zoom Cloud."""

    def __init__(self, message_queue):
        super().__init__(daemon=True)
        self.queue = message_queue

    def run(self):
        try:
            zoom = ZoomClient()
            recording = zoom.get_latest_recording()
            if recording:
                self.queue.put({"type": "files_loaded", "files": [recording]})
            else:
                self.queue.put({"type": "files_loaded", "files": []})
        except Exception as e:
            logger.error(f"Failed to fetch Zoom recordings: {e}")
            self.queue.put({"type": "files_loaded", "files": None, "error": str(e)})


class PipelineWorker(threading.Thread):
    """
    Background thread that processes recordings through the full pipeline.

    Pipeline: Download from Zoom → Rename → Upload to SharePoint →
              Upload to Vimeo → Delete from Zoom → Complete

    Posts status messages to the queue — never touches tkinter directly.
    """

    def __init__(self, work_items: list[dict], message_queue):
        """
        Args:
            work_items: list of dicts, each with:
                - recording: dict from Zoom get_latest_recording()
                - sbc_name: user-approved SBC name (e.g. "SBC-Jan-13-1")
            message_queue: queue.Queue for posting updates to GUI
        """
        super().__init__(daemon=True)
        self.work_items = work_items
        self.queue = message_queue
        self._cancel_requested = False

    def cancel(self):
        self._cancel_requested = True

    def run(self):
        processed = 0
        failed = 0

        try:
            zoom = ZoomClient()
            sharepoint = SharePointClient()
            vimeo = VimeoClient()
            tracker = ProcessedFileTracker()
        except Exception as e:
            self._log(f"Failed to initialize clients: {e}", "error")
            self.queue.put({
                "type": "pipeline_done",
                "processed": 0,
                "failed": len(self.work_items),
            })
            return

        for item in self.work_items:
            if self._cancel_requested:
                self._log("Processing cancelled.", "warning")
                break

            recording = item["recording"]
            sbc_name = item["sbc_name"]
            recording_id = recording["recording_id"]
            topic = recording.get("topic", recording.get("filename", "recording"))
            local_path = None

            try:
                if tracker.is_processed(recording_id):
                    self._log(f"Skipping {topic} (already processed)")
                    self._set_status(recording_id, "Complete")
                    continue

                # Resume partial processing
                partial = tracker.is_partially_processed(recording_id)
                if partial:
                    status = partial["status"]
                    self._log(f"Resuming {topic} (status: {status})")

                    if status == "partial_sharepoint":
                        # Need Vimeo upload + Zoom delete
                        self._set_status(recording_id, "Downloading")
                        local_path = zoom.download_recording(recording)
                        sbc_filename = partial.get("filename", f"{sbc_name}.mp4")
                        renamed_path = local_path.parent / sbc_filename
                        local_path.rename(renamed_path)
                        local_path = renamed_path

                        self._set_status(recording_id, "Uploading to Vimeo")
                        file_info = {"name": sbc_filename, "created_datetime": recording.get("date", "")}
                        metadata = build_video_metadata(file_info, sbc_name=partial.get("sbc_name", sbc_name))
                        vimeo_result = vimeo.upload_video(
                            file_path=local_path,
                            title=metadata["title"],
                            description=metadata["description"],
                        )
                        tracker.mark_vimeo_uploaded(recording_id, vimeo_result["video_url"])
                        self._log(f"Vimeo upload complete: {vimeo_result['video_url']}")

                        self._set_status(recording_id, "Deleting from Zoom")
                        zoom.delete_recording(recording["meeting_id"], recording_id)
                        tracker.mark_completed(recording_id)

                    elif status == "partial_vimeo":
                        # Just need Zoom delete
                        self._set_status(recording_id, "Deleting from Zoom")
                        zoom.delete_recording(recording["meeting_id"], recording_id)
                        tracker.mark_completed(recording_id)

                    self._set_status(recording_id, "Complete")
                    self._log(f"Completed (resumed): {sbc_name}", "success")
                    processed += 1
                    continue

                # Full processing pipeline
                sbc_filename = f"{sbc_name}.mp4"

                # Step 1: Download from Zoom
                self._set_status(recording_id, "Downloading")
                self._log(f"Downloading from Zoom: {topic}...")
                local_path = zoom.download_recording(recording)

                # Step 2: Rename local file
                self._set_status(recording_id, "Renaming")
                renamed_path = local_path.parent / sbc_filename
                local_path.rename(renamed_path)
                local_path = renamed_path
                self._log(f"Renamed to {sbc_filename}")
                tracker.increment_sbc_number()

                # Step 3: Upload to SharePoint
                self._set_status(recording_id, "Uploading to SharePoint")
                self._log(f"Uploading to SharePoint: {sbc_filename}")
                sharepoint.upload_file(local_path, sbc_filename)
                tracker.mark_sharepoint_uploaded(recording_id, sbc_filename, sbc_name=sbc_name)
                self._log("SharePoint upload complete.")

                # Step 4: Upload to Vimeo
                self._set_status(recording_id, "Uploading to Vimeo")
                file_info = {"name": sbc_filename, "created_datetime": recording.get("date", "")}
                metadata = build_video_metadata(file_info, sbc_name=sbc_name)
                self._log(f"Uploading to Vimeo: {metadata['title']}")
                vimeo_result = vimeo.upload_video(
                    file_path=local_path,
                    title=metadata["title"],
                    description=metadata["description"],
                )
                tracker.mark_vimeo_uploaded(recording_id, vimeo_result["video_url"])
                self._log(f"Vimeo upload complete: {vimeo_result['video_url']}")

                # Step 5: Delete from Zoom
                self._set_status(recording_id, "Deleting from Zoom")
                self._log("Deleting recording from Zoom Cloud...")
                zoom.delete_recording(recording["meeting_id"], recording_id)

                # Done
                tracker.mark_completed(recording_id)
                self._set_status(recording_id, "Complete")
                self._log(
                    f"Completed: {sbc_name} | Vimeo: {vimeo_result['video_url']}",
                    "success",
                )
                processed += 1

            except Exception as e:
                logger.error(f"Pipeline failed for {topic}: {e}", exc_info=True)
                tracker.mark_failed(recording_id, topic, str(e))
                self._set_status(recording_id, "Failed")
                self._log(f"FAILED: {topic} - {e}", "error")
                failed += 1
            finally:
                if local_path and local_path.exists():
                    cleanup_temp_file(local_path)

        self.queue.put({
            "type": "pipeline_done",
            "processed": processed,
            "failed": failed,
        })

    def _log(self, message: str, level: str = "info"):
        self.queue.put({"type": "log", "message": message, "level": level})

    def _set_status(self, item_id: str, status: str):
        self.queue.put({"type": "file_status", "item_id": item_id, "status": status})
