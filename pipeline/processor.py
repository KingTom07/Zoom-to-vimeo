from clients.zoom_client import ZoomClient
from clients.sharepoint_client import SharePointClient
from clients.vimeo_client import VimeoClient
from pipeline.tracker import ProcessedFileTracker
from templates.video_metadata import build_sbc_name, build_video_metadata
from utils.logger import get_logger
from utils.cleanup import cleanup_temp_file

logger = get_logger(__name__)


class PipelineProcessor:
    def __init__(self):
        self.zoom = ZoomClient()
        self.sharepoint = SharePointClient()
        self.vimeo = VimeoClient()
        self.tracker = ProcessedFileTracker()

    def run(self) -> dict:
        """
        Execute the full pipeline:
        1. Get latest recording from Zoom Cloud
        2. Download from Zoom
        3. Rename with SBC naming
        4. Upload to SharePoint (archive)
        5. Upload to Vimeo
        6. Delete from Zoom Cloud
        7. Track as completed

        Returns a summary dict with counts and any errors.
        """
        summary = {"processed": 0, "skipped": 0, "failed": 0, "errors": []}

        try:
            recording = self.zoom.get_latest_recording()
        except Exception as e:
            logger.error(f"Failed to list Zoom recordings: {e}")
            summary["errors"].append(f"Zoom listing failed: {e}")
            return summary

        if recording is None:
            logger.info("No new recordings found in Zoom.")
            return summary

        recording_id = recording["recording_id"]

        # Skip already completed
        if self.tracker.is_processed(recording_id):
            logger.debug(f"Skipping already processed: {recording['topic']}")
            summary["skipped"] += 1
            return summary

        # Resume partial processing
        partial = self.tracker.is_partially_processed(recording_id)
        if partial:
            logger.info(f"Resuming partial processing for: {recording['topic']}")
            try:
                self._resume_partial(recording, partial)
                summary["processed"] += 1
            except Exception as e:
                logger.error(f"Failed to resume: {e}")
                summary["failed"] += 1
                summary["errors"].append(f"{recording['topic']}: Resume failed - {e}")
            return summary

        # Full processing pipeline
        try:
            self._process_recording(recording)
            summary["processed"] += 1
        except Exception as e:
            logger.error(f"Pipeline failed for {recording['topic']}: {e}")
            self.tracker.mark_failed(recording_id, recording["filename"], str(e))
            summary["failed"] += 1
            summary["errors"].append(f"{recording['topic']}: {e}")

        logger.info(
            f"Pipeline complete: {summary['processed']} processed, "
            f"{summary['skipped']} skipped, {summary['failed']} failed"
        )
        return summary

    def _process_recording(self, recording: dict):
        """Process a single recording through the full pipeline."""
        recording_id = recording["recording_id"]
        local_path = None

        try:
            logger.info(f"=== Processing: {recording['topic']} ===")

            # Generate SBC name
            episode_number = self.tracker.get_next_sbc_number()
            file_info = {
                "name": recording["filename"],
                "created_datetime": recording.get("date", ""),
            }
            sbc_name = build_sbc_name(file_info, episode_number)
            sbc_filename = f"{sbc_name}.mp4"
            logger.info(f"Assigned name: {sbc_name} (episode #{episode_number})")

            self.tracker.increment_sbc_number()

            # Download from Zoom
            local_path = self.zoom.download_recording(recording)

            # Rename local file to SBC name
            renamed_path = local_path.parent / sbc_filename
            local_path.rename(renamed_path)
            local_path = renamed_path
            logger.info(f"Renamed local file to {sbc_filename}")

            # Upload to SharePoint (archive)
            logger.info(f"Uploading to SharePoint: {sbc_filename}")
            self.sharepoint.upload_file(local_path, sbc_filename)
            self.tracker.mark_sharepoint_uploaded(recording_id, sbc_filename, sbc_name=sbc_name)

            # Upload to Vimeo
            metadata = build_video_metadata(file_info, sbc_name=sbc_name)
            logger.info(f"Uploading to Vimeo: {metadata['title']}")
            vimeo_result = self.vimeo.upload_video(
                file_path=local_path,
                title=metadata["title"],
                description=metadata["description"],
            )
            self.tracker.mark_vimeo_uploaded(recording_id, vimeo_result["video_url"])

            # Delete from Zoom Cloud
            logger.info("Deleting recording from Zoom Cloud...")
            self.zoom.delete_recording(recording["meeting_id"], recording_id)

            # Mark fully completed
            self.tracker.mark_completed(recording_id)

            logger.info(
                f"=== Completed: {sbc_name} ===\n"
                f"  SharePoint: {sbc_filename}\n"
                f"  Vimeo: {vimeo_result['video_url']}\n"
                f"  Zoom: deleted"
            )

        finally:
            if local_path and local_path.exists():
                cleanup_temp_file(local_path)

    def _resume_partial(self, recording: dict, partial: dict):
        """Resume processing from a partial state."""
        recording_id = recording["recording_id"]
        status = partial["status"]
        sbc_name = partial.get("sbc_name", recording["topic"])
        sbc_filename = partial.get("filename", f"{sbc_name}.mp4")
        local_path = None

        try:
            if status == "partial_sharepoint":
                # Need to upload to Vimeo and delete from Zoom
                local_path = self.zoom.download_recording(recording)
                renamed_path = local_path.parent / sbc_filename
                local_path.rename(renamed_path)
                local_path = renamed_path

                file_info = {"name": sbc_filename, "created_datetime": recording.get("date", "")}
                metadata = build_video_metadata(file_info, sbc_name=sbc_name)
                vimeo_result = self.vimeo.upload_video(
                    file_path=local_path,
                    title=metadata["title"],
                    description=metadata["description"],
                )
                self.tracker.mark_vimeo_uploaded(recording_id, vimeo_result["video_url"])

                self.zoom.delete_recording(recording["meeting_id"], recording_id)
                self.tracker.mark_completed(recording_id)

            elif status == "partial_vimeo":
                # Just need to delete from Zoom
                self.zoom.delete_recording(recording["meeting_id"], recording_id)
                self.tracker.mark_completed(recording_id)

        finally:
            if local_path and local_path.exists():
                cleanup_temp_file(local_path)
