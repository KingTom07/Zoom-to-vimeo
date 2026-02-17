import tkinter as tk
from tkinter import ttk


class StatusBar(ttk.Frame):
    """Connection status indicators for Zoom, SharePoint, Vimeo."""

    SERVICES = ("Zoom", "SharePoint", "Vimeo")

    def __init__(self, parent):
        super().__init__(parent)

        self._indicators = {}

        lbl = ttk.Label(self, text="Connections:", font=("Segoe UI", 9, "bold"))
        lbl.pack(side=tk.LEFT, padx=(0, 10))

        for service in self.SERVICES:
            frame = ttk.Frame(self)
            frame.pack(side=tk.LEFT, padx=(0, 16))

            canvas = tk.Canvas(frame, width=14, height=14, highlightthickness=0)
            canvas.pack(side=tk.LEFT, padx=(0, 4))
            circle = canvas.create_oval(1, 1, 13, 13, fill="#999999", outline="#777777")

            label = ttk.Label(frame, text=service)
            label.pack(side=tk.LEFT)

            self._indicators[service.lower()] = {
                "canvas": canvas,
                "circle": circle,
            }

    def set_status(self, service: str, connected: bool):
        """Update indicator: green if connected, red if not."""
        ind = self._indicators.get(service.lower())
        if ind:
            color = "#2ecc71" if connected else "#e74c3c"
            outline = "#27ae60" if connected else "#c0392b"
            ind["canvas"].itemconfig(ind["circle"], fill=color, outline=outline)
