"""
Step8up Zoom Recording Automation
Zoom Cloud -> SharePoint -> Vimeo Pipeline

Usage:
    python main.py --mode once              # Process latest recording
    python main.py --dry-run                # Preview without processing
    python main.py --mode schedule --interval 30  # Check every 30 min
"""
import argparse
import time
import sys
from pipeline.processor import PipelineProcessor
from utils.logger import get_logger

logger = get_logger("main")


def main():
    parser = argparse.ArgumentParser(
        description="Step8up: Zoom Cloud -> SharePoint -> Vimeo automation"
    )
    parser.add_argument(
        "--mode", choices=["once", "schedule"], default="once",
        help="Run once or on a schedule (default: once)"
    )
    parser.add_argument(
        "--interval", type=int, default=30,
        help="Minutes between checks in schedule mode (default: 30)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Check for new recordings without processing them"
    )
    args = parser.parse_args()

    logger.info("Step8up Automation starting...")
    logger.info(f"Mode: {args.mode}, Interval: {args.interval}m")

    if args.mode == "once":
        _run_once(args.dry_run)
    else:
        _run_scheduled(args.interval, args.dry_run)


def _run_once(dry_run: bool):
    if dry_run:
        from clients.zoom_client import ZoomClient
        from pipeline.tracker import ProcessedFileTracker

        zoom = ZoomClient()
        tracker = ProcessedFileTracker()
        recording = zoom.get_latest_recording()

        if recording is None:
            logger.info("Dry run: No recordings found in Zoom Cloud.")
            return

        if tracker.is_processed(recording["recording_id"]):
            logger.info("Dry run: Latest recording already processed.")
            return

        size_mb = recording["size"] / (1024 * 1024)
        logger.info(
            f"Dry run: Would process:\n"
            f"  Topic: {recording['topic']}\n"
            f"  Date: {recording['date']}\n"
            f"  Size: {size_mb:.1f} MB"
        )
        return

    processor = PipelineProcessor()
    summary = processor.run()

    if summary["errors"]:
        logger.warning(f"Completed with {len(summary['errors'])} error(s)")
        sys.exit(1)
    else:
        logger.info("Completed successfully.")


def _run_scheduled(interval_minutes: int, dry_run: bool):
    """Run the pipeline repeatedly on a fixed interval."""
    logger.info(
        f"Scheduled mode: checking every {interval_minutes} minutes. Ctrl+C to stop."
    )
    while True:
        try:
            _run_once(dry_run)
        except KeyboardInterrupt:
            logger.info("Shutting down (keyboard interrupt).")
            break
        except Exception as e:
            logger.error(f"Unhandled error in pipeline run: {e}", exc_info=True)

        logger.info(f"Next check in {interval_minutes} minutes...")
        try:
            time.sleep(interval_minutes * 60)
        except KeyboardInterrupt:
            logger.info("Shutting down (keyboard interrupt).")
            break


if __name__ == "__main__":
    main()
