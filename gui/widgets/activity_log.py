import tkinter as tk
from tkinter import ttk, scrolledtext
from datetime import datetime


class ActivityLog(ttk.Frame):
    """Timestamped, color-coded activity log panel."""

    def __init__(self, parent, height=8):
        super().__init__(parent)

        label = ttk.Label(self, text="Activity Log")
        label.pack(anchor=tk.W)

        self.text = scrolledtext.ScrolledText(
            self, height=height, state=tk.DISABLED,
            wrap=tk.WORD, font=("Consolas", 9),
        )
        self.text.pack(fill=tk.X, expand=False)

        self.text.tag_configure("info", foreground="black")
        self.text.tag_configure("warning", foreground="#f39c12")
        self.text.tag_configure("error", foreground="#e74c3c")
        self.text.tag_configure("success", foreground="#27ae60")

    def log(self, message: str, level: str = "info"):
        """Append a timestamped message to the log."""
        self.text.config(state=tk.NORMAL)
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.text.insert(tk.END, f"[{timestamp}] {message}\n", level)
        self.text.see(tk.END)
        self.text.config(state=tk.DISABLED)

    def clear(self):
        self.text.config(state=tk.NORMAL)
        self.text.delete("1.0", tk.END)
        self.text.config(state=tk.DISABLED)
