import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from PIL import Image, ImageTk
import queue

from gui.widgets.status_bar import StatusBar
from gui.widgets.toolbar import Toolbar
from gui.widgets.recording_table import RecordingTable
from gui.widgets.activity_log import ActivityLog
from gui.processing.connection_checker import ConnectionChecker
from gui.processing.worker import RefreshWorker, PipelineWorker
from pipeline.tracker import ProcessedFileTracker
from templates.video_metadata import build_sbc_name

LOGO_PATH = Path(__file__).resolve().parent.parent / "images" / "images.jpeg"


class Step8upApp:
    """Main application window for the Step8up Recording Processor."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Step8up - Recording Processor")
        self.root.geometry("1000x700")
        self.root.minsize(800, 500)

        # Set window icon
        self._set_window_icon()

        # Message queue for thread-safe communication
        self.message_queue = queue.Queue()

        # State
        self._recordings = []   # Raw recording dicts from Zoom
        self._worker = None     # Current PipelineWorker thread

        self._build_ui()
        self._poll_queue()
        self._check_connections()

    def _set_window_icon(self):
        """Set the taskbar/title bar icon from the logo."""
        try:
            icon_img = Image.open(LOGO_PATH)
            icon_img = icon_img.resize((32, 32), Image.LANCZOS)
            self._icon_photo = ImageTk.PhotoImage(icon_img)
            self.root.iconphoto(True, self._icon_photo)
        except Exception:
            pass  # Skip if image can't be loaded

    def _load_header_logo(self, parent):
        """Load and display the logo in the header (top-right)."""
        try:
            img = Image.open(LOGO_PATH)
            # Scale to 48px height, maintain aspect ratio
            aspect = img.width / img.height
            new_h = 48
            new_w = int(new_h * aspect)
            img = img.resize((new_w, new_h), Image.LANCZOS)
            self._header_logo = ImageTk.PhotoImage(img)
            logo_label = ttk.Label(parent, image=self._header_logo)
            logo_label.pack(side=tk.RIGHT, padx=(10, 0))
        except Exception:
            pass  # Skip if image can't be loaded

    def _build_ui(self):
        # Title bar area
        header = ttk.Frame(self.root)
        header.pack(fill=tk.X, padx=10, pady=(10, 0))

        title_label = ttk.Label(
            header, text="Step8up Recording Processor",
            font=("Segoe UI", 14, "bold"),
        )
        title_label.pack(side=tk.LEFT)

        # Logo top-right
        self._load_header_logo(header)

        # Status bar
        self.status_bar = StatusBar(self.root)
        self.status_bar.pack(fill=tk.X, padx=10, pady=(8, 0))

        # Separator
        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=10, pady=8)

        # Toolbar
        self.toolbar = Toolbar(
            self.root,
            on_refresh=self._on_refresh,
            on_process=self._on_process,
        )
        self.toolbar.pack(fill=tk.X, padx=10, pady=(0, 5))

        # Hint label
        hint = ttk.Label(
            self.root,
            text="Double-click an SBC Name to edit it before processing.",
            foreground="#666666", font=("Segoe UI", 8),
        )
        hint.pack(anchor=tk.W, padx=12)

        # Recording table (fills remaining space)
        self.table = RecordingTable(self.root)
        self.table.pack(fill=tk.BOTH, expand=True, padx=10, pady=(2, 5))

        # Activity log (fixed height at bottom)
        self.activity_log = ActivityLog(self.root, height=8)
        self.activity_log.pack(fill=tk.X, padx=10, pady=(0, 10))

    # --- Queue polling ---

    def _poll_queue(self):
        """Check for messages from worker threads (every 100ms)."""
        while not self.message_queue.empty():
            try:
                msg = self.message_queue.get_nowait()
                self._handle_message(msg)
            except queue.Empty:
                break
        self.root.after(100, self._poll_queue)

    def _handle_message(self, msg: dict):
        """Route messages from background threads to widgets."""
        msg_type = msg.get("type")

        if msg_type == "connection_result":
            service = msg["service"]
            connected = msg["connected"]
            self.status_bar.set_status(service, connected)
            status_text = "Connected" if connected else "Not connected"
            level = "success" if connected else "error"
            self.activity_log.log(f"{service.title()}: {status_text}", level)

        elif msg_type == "files_loaded":
            self._handle_files_loaded(msg)

        elif msg_type == "log":
            self.activity_log.log(msg["message"], msg.get("level", "info"))

        elif msg_type == "file_status":
            self.table.update_status(msg["item_id"], msg["status"])

        elif msg_type == "pipeline_done":
            self._handle_pipeline_done(msg)

    # --- Connection check ---

    def _check_connections(self):
        self.activity_log.log("Checking service connections...")
        checker = ConnectionChecker(self.message_queue)
        checker.start()

    # --- Refresh (Fetch from Zoom) ---

    def _on_refresh(self):
        self.toolbar.set_buttons_enabled(False)
        self.toolbar.set_count_text("Scanning...")
        self.activity_log.log("Fetching latest recording from Zoom...")
        worker = RefreshWorker(self.message_queue)
        worker.start()

    def _handle_files_loaded(self, msg: dict):
        if msg.get("error") or msg["files"] is None:
            error = msg.get("error", "Unknown error")
            messagebox.showerror(
                "Zoom Error",
                f"Could not fetch recordings from Zoom.\n\n{error}\n\n"
                "Please check your internet connection and .env settings.",
            )
            self.activity_log.log(f"Zoom fetch failed: {error}", "error")
            self.toolbar.set_buttons_enabled(True)
            self.toolbar.set_count_text("")
            return

        all_recordings = msg["files"]

        # Filter out already-processed recordings
        tracker = ProcessedFileTracker()
        new_recordings = [
            r for r in all_recordings
            if not tracker.is_processed(r["recording_id"])
        ]

        # Pre-compute SBC names
        next_num = tracker.get_next_sbc_number()
        table_data = []
        for i, recording in enumerate(new_recordings):
            file_info = {
                "name": recording.get("filename", recording.get("topic", "recording")),
                "created_datetime": recording.get("date", ""),
            }
            sbc_name = build_sbc_name(file_info, next_num + i)

            # Format size for display
            size_mb = recording.get("size", 0) / (1024 * 1024)
            size_str = f"{size_mb:.0f} MB"

            # Format date
            date_raw = recording.get("date", "")
            date_str = date_raw[:10] if date_raw else ""

            # Check partial state
            partial = tracker.is_partially_processed(recording["recording_id"])
            if partial:
                status_label = "SP Done" if partial["status"] == "partial_sharepoint" else "Vimeo Done"
            else:
                status_label = "New"

            table_data.append({
                "item_id": recording["recording_id"],
                "original": recording.get("topic", recording.get("filename", "")),
                "sbc_name": partial.get("sbc_name", sbc_name) if partial else sbc_name,
                "date": date_str,
                "size": size_str,
                "status": status_label,
            })

        self._recordings = new_recordings
        self.table.populate(table_data)

        count = len(new_recordings)
        self.toolbar.set_count_text(f"{count} new recording(s)")
        self.activity_log.log(
            f"Found {count} new recording(s) from Zoom.",
            "success" if count > 0 else "info",
        )
        self.toolbar.set_buttons_enabled(True)

    # --- Process ---

    def _on_process(self):
        selected_ids = self.table.get_selected_items()
        if not selected_ids:
            messagebox.showinfo(
                "Nothing to Process",
                "No recordings found. Click 'Fetch from Zoom' first.",
            )
            return

        # Build work list with user-edited SBC names
        work_items = []
        for item_id in selected_ids:
            sbc_name = self.table.get_sbc_name(item_id)
            recording = next(
                (r for r in self._recordings if r["recording_id"] == item_id), None
            )
            if recording:
                work_items.append({
                    "recording": dict(recording),  # copy to avoid mutation issues
                    "sbc_name": sbc_name,
                })

        if not work_items:
            return

        count = len(work_items)
        names = "\n".join(f"  - {item['sbc_name']}" for item in work_items[:10])
        if count > 10:
            names += f"\n  ... and {count - 10} more"

        if not messagebox.askyesno(
            "Confirm Processing",
            f"Process {count} recording(s)?\n\n{names}\n\n"
            "Each recording will be downloaded from Zoom, uploaded to "
            "SharePoint and Vimeo, then deleted from Zoom.",
        ):
            return

        self.toolbar.set_buttons_enabled(False)
        self.activity_log.log(f"Starting processing of {count} recording(s)...")

        self._worker = PipelineWorker(work_items, self.message_queue)
        self._worker.start()

    def _handle_pipeline_done(self, msg: dict):
        processed = msg["processed"]
        failed = msg["failed"]
        self._worker = None
        self.toolbar.set_buttons_enabled(True)

        if failed == 0:
            self.activity_log.log(
                f"All done! {processed} recording(s) processed successfully.",
                "success",
            )
            messagebox.showinfo(
                "Processing Complete",
                f"Successfully processed {processed} recording(s).",
            )
        else:
            self.activity_log.log(
                f"Finished: {processed} processed, {failed} failed.",
                "warning",
            )
            messagebox.showwarning(
                "Processing Complete",
                f"{processed} processed, {failed} failed.\n\n"
                "Check the activity log for details.",
            )

    # --- Run ---

    def run(self):
        self.root.mainloop()
