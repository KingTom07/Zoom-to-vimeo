"""
Step8up Pipeline - Mock Test

Simulates the full pipeline without any real API credentials.
Tests: SBC naming, continuous numbering, date extraction, file tracking,
       video metadata generation, and pipeline flow.

Usage:
    python test_pipeline.py
"""
import json
from pathlib import Path
from datetime import datetime
from pipeline.tracker import ProcessedFileTracker
from templates.video_metadata import build_sbc_name, build_video_metadata
from config import settings

# Colors for terminal output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
RESET = "\033[0m"

passed = 0
failed = 0


def check(test_name: str, condition: bool, detail: str = ""):
    """Assert a test condition and print result."""
    global passed, failed
    if condition:
        passed += 1
        print(f"  {GREEN}PASS{RESET}  {test_name}")
    else:
        failed += 1
        print(f"  {RED}FAIL{RESET}  {test_name}")
        if detail:
            print(f"        {detail}")


def test_sbc_naming():
    """Test SBC name generation from various Zoom filename formats."""
    print(f"\n{BOLD}=== Test: SBC Naming ==={RESET}")

    # Standard Zoom cloud recording filename
    file1 = {
        "name": "GMT20260113-140000_Recording.mp4",
        "created_datetime": "2026-01-13T14:00:00Z",
    }
    name1 = build_sbc_name(file1, 1)
    check("Zoom GMT format -> SBC-Jan-13-1", name1 == "SBC-Jan-13-1", f"Got: {name1}")

    # Date in filename as YYYY-MM-DD
    file2 = {
        "name": "Training Session 2026-02-03.mp4",
        "created_datetime": "2026-02-03T10:00:00Z",
    }
    name2 = build_sbc_name(file2, 2)
    check("YYYY-MM-DD format -> SBC-Feb-03-2", name2 == "SBC-Feb-03-2", f"Got: {name2}")

    # Date in filename as YYYYMMDD
    file3 = {
        "name": "20260320_recording.mp4",
        "created_datetime": "2026-03-20T09:00:00Z",
    }
    name3 = build_sbc_name(file3, 3)
    check("YYYYMMDD format -> SBC-Mar-20-3", name3 == "SBC-Mar-20-3", f"Got: {name3}")

    # No date in filename, falls back to created_datetime
    file4 = {
        "name": "zoom_recording_final.mp4",
        "created_datetime": "2026-04-15T16:30:00Z",
    }
    name4 = build_sbc_name(file4, 10)
    check("Fallback to created date -> SBC-Apr-15-10", name4 == "SBC-Apr-15-10", f"Got: {name4}")

    # Higher episode number
    file5 = {
        "name": "GMT20260525-090000_Recording.mp4",
        "created_datetime": "2026-05-25T09:00:00Z",
    }
    name5 = build_sbc_name(file5, 47)
    check("High episode number -> SBC-May-25-47", name5 == "SBC-May-25-47", f"Got: {name5}")

    # Using Zoom "date" field (ISO format) instead of "created_datetime"
    file6 = {
        "name": "zoom_recording.mp4",
        "date": "2026-06-10T14:00:00Z",
    }
    name6 = build_sbc_name(file6, 5)
    check("Zoom date field fallback -> SBC-Jun-10-5", name6 == "SBC-Jun-10-5", f"Got: {name6}")


def test_continuous_numbering():
    """Test that the SBC counter increments correctly and persists."""
    print(f"\n{BOLD}=== Test: Continuous Numbering ==={RESET}")

    # Use a temp tracker file
    test_tracker_path = settings.DATA_DIR / "test_tracker.json"
    try:
        # Start fresh
        if test_tracker_path.exists():
            test_tracker_path.unlink()

        tracker = ProcessedFileTracker(path=test_tracker_path)

        # Should start at 1
        check("Starts at 1", tracker.get_next_sbc_number() == 1)

        # Increment a few times
        tracker.increment_sbc_number()
        check("After 1 increment -> 2", tracker.get_next_sbc_number() == 2)

        tracker.increment_sbc_number()
        tracker.increment_sbc_number()
        check("After 3 increments -> 4", tracker.get_next_sbc_number() == 4)

        # Persist and reload
        tracker2 = ProcessedFileTracker(path=test_tracker_path)
        check("Persists after reload -> 4", tracker2.get_next_sbc_number() == 4)

        tracker2.increment_sbc_number()
        check("Continues after reload -> 5", tracker2.get_next_sbc_number() == 5)

    finally:
        if test_tracker_path.exists():
            test_tracker_path.unlink()


def test_file_tracking():
    """Test the processed file tracker states: new -> partial_sharepoint -> partial_vimeo -> completed."""
    print(f"\n{BOLD}=== Test: File Tracking ==={RESET}")

    test_tracker_path = settings.DATA_DIR / "test_tracker2.json"
    try:
        if test_tracker_path.exists():
            test_tracker_path.unlink()

        tracker = ProcessedFileTracker(path=test_tracker_path)
        rec_id = "zoom-rec-001"

        # New file should not be processed
        check("New file is not processed", not tracker.is_processed(rec_id))
        check("New file is not partial", tracker.is_partially_processed(rec_id) is None)

        # Mark SharePoint uploaded (partial state)
        tracker.mark_sharepoint_uploaded(rec_id, "SBC-Jan-13-1.mp4", sbc_name="SBC-Jan-13-1")
        check("After SP upload: not fully processed", not tracker.is_processed(rec_id))
        partial = tracker.is_partially_processed(rec_id)
        check("After SP upload: is partial", partial is not None)
        check("Partial status is partial_sharepoint", partial.get("status") == "partial_sharepoint")
        check("Partial has sbc_name", partial.get("sbc_name") == "SBC-Jan-13-1")

        # Mark Vimeo uploaded (still partial — not yet deleted from Zoom)
        tracker.mark_vimeo_uploaded(rec_id, "https://vimeo.com/123456789")
        check("After Vimeo upload: not fully processed", not tracker.is_processed(rec_id))
        partial2 = tracker.is_partially_processed(rec_id)
        check("After Vimeo upload: still partial", partial2 is not None)
        check("Partial status is partial_vimeo", partial2.get("status") == "partial_vimeo")
        check("Partial has vimeo_url", "vimeo.com" in partial2.get("vimeo_url", ""))

        # Mark completed (after Zoom deletion)
        tracker.mark_completed(rec_id)
        check("After completion: is processed", tracker.is_processed(rec_id))
        check("After completion: not partial", tracker.is_partially_processed(rec_id) is None)

        # Test failed state
        rec_id2 = "zoom-rec-002"
        tracker.mark_failed(rec_id2, "broken.mp4", "Network error")
        check("Failed file is not processed", not tracker.is_processed(rec_id2))

    finally:
        if test_tracker_path.exists():
            test_tracker_path.unlink()


def test_video_metadata():
    """Test Vimeo metadata generation with SBC names."""
    print(f"\n{BOLD}=== Test: Video Metadata ==={RESET}")

    file_info = {
        "name": "SBC-Jan-13-1.mp4",
        "created_datetime": "2026-01-13T14:00:00Z",
    }

    # With SBC name
    meta = build_video_metadata(file_info, sbc_name="SBC-Jan-13-1")
    check("Title is SBC name", meta["title"] == "SBC-Jan-13-1")
    check("Description is not empty", len(meta["description"]) > 0)
    check("Description contains SBC name", "SBC-Jan-13-1" in meta["description"])

    # Without SBC name (fallback)
    file_info2 = {
        "name": "Some Random Recording.mp4",
        "created_datetime": "2026-02-10T10:00:00Z",
    }
    meta2 = build_video_metadata(file_info2)
    check("Fallback title from filename", "Some Random Recording" in meta2["title"])

    # Title length limit (Vimeo = 128 chars)
    file_info3 = {
        "name": "A" * 150 + ".mp4",
        "created_datetime": "2026-03-01T10:00:00Z",
    }
    meta3 = build_video_metadata(file_info3)
    check("Title capped at 128 chars", len(meta3["title"]) <= 128)


def test_full_mock_pipeline():
    """Simulate the full pipeline with mock data (no API calls)."""
    print(f"\n{BOLD}=== Test: Full Mock Pipeline ==={RESET}")

    test_tracker_path = settings.DATA_DIR / "test_pipeline_tracker.json"
    try:
        if test_tracker_path.exists():
            test_tracker_path.unlink()

        tracker = ProcessedFileTracker(path=test_tracker_path)

        # Simulate 4 Zoom recordings
        mock_recordings = [
            {
                "recording_id": "zoom-001",
                "meeting_id": "m001",
                "topic": "SBC Training Session",
                "filename": "SBC Training Session_2026-01-13.mp4",
                "date": "2026-01-13T14:00:00Z",
                "size": 524288000,
                "download_url": "",
            },
            {
                "recording_id": "zoom-002",
                "meeting_id": "m002",
                "topic": "SBC Training Session",
                "filename": "SBC Training Session_2026-01-13.mp4",
                "date": "2026-01-13T16:00:00Z",
                "size": 312000000,
                "download_url": "",
            },
            {
                "recording_id": "zoom-003",
                "meeting_id": "m003",
                "topic": "SBC Training Session",
                "filename": "SBC Training Session_2026-01-20.mp4",
                "date": "2026-01-20T14:00:00Z",
                "size": 456000000,
                "download_url": "",
            },
            {
                "recording_id": "zoom-004",
                "meeting_id": "m004",
                "topic": "SBC Training Session",
                "filename": "SBC Training Session_2026-01-27.mp4",
                "date": "2026-01-27T14:00:00Z",
                "size": 389000000,
                "download_url": "",
            },
        ]

        results = []
        for recording in mock_recordings:
            rec_id = recording["recording_id"]

            if tracker.is_processed(rec_id):
                continue

            # Generate SBC name
            episode = tracker.get_next_sbc_number()
            file_info = {
                "name": recording["filename"],
                "created_datetime": recording.get("date", ""),
            }
            sbc_name = build_sbc_name(file_info, episode)
            sbc_filename = f"{sbc_name}.mp4"

            # Simulate rename + increment
            tracker.increment_sbc_number()

            # Simulate SharePoint upload
            tracker.mark_sharepoint_uploaded(rec_id, sbc_filename, sbc_name=sbc_name)

            # Simulate Vimeo upload
            fake_vimeo_url = f"https://vimeo.com/{900000000 + episode}"
            tracker.mark_vimeo_uploaded(rec_id, fake_vimeo_url)

            # Simulate Zoom deletion + mark completed
            tracker.mark_completed(rec_id)

            results.append({
                "sbc_name": sbc_name,
                "sbc_filename": sbc_filename,
                "vimeo_url": fake_vimeo_url,
            })

        # Verify results
        check("Processed 4 recordings", len(results) == 4)
        check("File 1: SBC-Jan-13-1", results[0]["sbc_name"] == "SBC-Jan-13-1")
        check("File 2: SBC-Jan-13-2", results[1]["sbc_name"] == "SBC-Jan-13-2")
        check("File 3: SBC-Jan-20-3", results[2]["sbc_name"] == "SBC-Jan-20-3")
        check("File 4: SBC-Jan-27-4", results[3]["sbc_name"] == "SBC-Jan-27-4")
        check("Counter at 5", tracker.get_next_sbc_number() == 5)
        check("All marked completed", all(
            tracker.is_processed(r["recording_id"]) for r in mock_recordings
        ))

        # Print the simulated results
        print(f"\n  {YELLOW}Simulated pipeline output:{RESET}")
        for r in results:
            print(f"    {r['sbc_filename']}  ->  Vimeo: {r['vimeo_url']}")

        # Re-run: all should be skipped
        skipped = sum(1 for r in mock_recordings if tracker.is_processed(r["recording_id"]))
        check("Re-run skips all 4", skipped == 4)

    finally:
        if test_tracker_path.exists():
            test_tracker_path.unlink()


def main():
    global passed, failed

    print(f"\n{BOLD}{'=' * 60}")
    print("  Step8up Pipeline - Mock Test Suite")
    print(f"{'=' * 60}{RESET}")

    test_sbc_naming()
    test_continuous_numbering()
    test_file_tracking()
    test_video_metadata()
    test_full_mock_pipeline()

    # Summary
    total = passed + failed
    print(f"\n{BOLD}{'=' * 60}")
    if failed == 0:
        print(f"  {GREEN}ALL {total} TESTS PASSED{RESET}")
    else:
        print(f"  {GREEN}{passed} passed{RESET}, {RED}{failed} failed{RESET} out of {total}")
    print(f"{'=' * 60}{RESET}\n")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    exit(main())
