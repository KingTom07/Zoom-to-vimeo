import tkinter as tk
from tkinter import ttk


class Toolbar(ttk.Frame):
    """Refresh and Process buttons with a file count label."""

    def __init__(self, parent, on_refresh, on_process):
        super().__init__(parent)

        self.refresh_btn = ttk.Button(
            self, text="Fetch from Zoom", command=on_refresh,
        )
        self.refresh_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.process_btn = ttk.Button(
            self, text="Process Selected", command=on_process,
        )
        self.process_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.count_label = ttk.Label(self, text="")
        self.count_label.pack(side=tk.LEFT, padx=(10, 0))

    def set_buttons_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.refresh_btn.config(state=state)
        self.process_btn.config(state=state)

    def set_count_text(self, text: str):
        self.count_label.config(text=text)
