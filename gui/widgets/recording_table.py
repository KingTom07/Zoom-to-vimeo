import tkinter as tk
from tkinter import ttk


class RecordingTable(ttk.Frame):
    """Treeview showing discovered recordings with inline SBC name editing."""

    COLUMNS = ("original", "sbc_name", "date", "size", "status")
    HEADINGS = {
        "original": "Original Filename",
        "sbc_name": "SBC Name",
        "date": "Date",
        "size": "Size",
        "status": "Status",
    }
    WIDTHS = {
        "original": 280,
        "sbc_name": 160,
        "date": 100,
        "size": 80,
        "status": 140,
    }

    def __init__(self, parent):
        super().__init__(parent)

        self.tree = ttk.Treeview(
            self, columns=self.COLUMNS, show="headings",
            selectmode="extended",
        )

        for col in self.COLUMNS:
            self.tree.heading(col, text=self.HEADINGS[col])
            self.tree.column(col, width=self.WIDTHS[col], minwidth=60)

        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Double-click to edit SBC name
        self.tree.bind("<Double-1>", self._on_double_click)

        # Status color tags
        self.tree.tag_configure("failed", foreground="#e74c3c")
        self.tree.tag_configure("complete", foreground="#27ae60")
        self.tree.tag_configure("processing", foreground="#2980b9")
        self.tree.tag_configure("new", foreground="black")

        # Current inline edit widget
        self._edit_entry = None
        self._edit_item_id = None

    def populate(self, files_data: list[dict]):
        """
        Clear and fill the table.

        files_data: list of dicts with keys:
            item_id, original, sbc_name, date, size, status
        """
        self._cancel_edit()
        self.tree.delete(*self.tree.get_children())
        for fd in files_data:
            self.tree.insert("", tk.END, iid=fd["item_id"], values=(
                fd["original"],
                fd["sbc_name"],
                fd["date"],
                fd["size"],
                fd["status"],
            ), tags=("new",))

    def update_status(self, item_id: str, status: str):
        """Update the status column and color tag for a row."""
        if not self.tree.exists(item_id):
            return

        current = list(self.tree.item(item_id, "values"))
        current[4] = status

        tag = "new"
        if status == "Failed":
            tag = "failed"
        elif status == "Complete":
            tag = "complete"
        elif status in ("Downloading", "Renaming", "Uploading to SharePoint",
                        "Uploading to Vimeo", "Deleting from Zoom"):
            tag = "processing"

        self.tree.item(item_id, values=tuple(current), tags=(tag,))

    def get_selected_items(self) -> list[str]:
        """Return selected item_ids, or all if none selected."""
        selected = self.tree.selection()
        if not selected:
            selected = self.tree.get_children()
        return list(selected)

    def get_sbc_name(self, item_id: str) -> str:
        """Get current SBC name for a row (may have been user-edited)."""
        return self.tree.set(item_id, "sbc_name")

    # --- Inline editing ---

    def _on_double_click(self, event):
        """Open an Entry overlay on the SBC Name cell."""
        if self.tree.identify_region(event.x, event.y) != "cell":
            return

        # SBC Name is column #2
        if self.tree.identify_column(event.x) != "#2":
            return

        item_id = self.tree.identify_row(event.y)
        if not item_id:
            return

        bbox = self.tree.bbox(item_id, column="sbc_name")
        if not bbox:
            return

        x, y, w, h = bbox
        self._cancel_edit()

        current_value = self.tree.set(item_id, "sbc_name")

        self._edit_entry = ttk.Entry(self.tree)
        self._edit_entry.place(x=x, y=y, width=w, height=h)
        self._edit_entry.insert(0, current_value)
        self._edit_entry.select_range(0, tk.END)
        self._edit_entry.focus_set()

        self._edit_item_id = item_id

        self._edit_entry.bind("<Return>", self._commit_edit)
        self._edit_entry.bind("<Escape>", lambda e: self._cancel_edit())
        self._edit_entry.bind("<FocusOut>", self._commit_edit)

    def _commit_edit(self, event=None):
        if self._edit_entry is None:
            return
        new_value = self._edit_entry.get().strip()
        if new_value and self._edit_item_id:
            self.tree.set(self._edit_item_id, "sbc_name", new_value)
        self._cancel_edit()

    def _cancel_edit(self):
        if self._edit_entry is not None:
            self._edit_entry.destroy()
            self._edit_entry = None
            self._edit_item_id = None
