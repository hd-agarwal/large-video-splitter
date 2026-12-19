import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import splitter
import merger

from globals import APP_WORKING_DIR


BACKGROUND = "#F3F6FB"
SURFACE = "#FFFFFF"
INK = "#17233A"
MUTED = "#718096"
ACCENT = "#356AE6"
ACCENT_LIGHT = "#EEF3FF"
BORDER = "#DCE4EF"


class FileSplitterUI:
    def __init__(self, window):
        self.window = window
        self.window.title("Large File Splitter")
        self.window.geometry("900x680")
        self.window.configure(bg=BACKGROUND)

        self.mode = tk.StringVar(value="split")
        self.paths = {
            "split_source": tk.StringVar(),
            "split_target": tk.StringVar(),
            "join_source": tk.StringVar(),
            "join_target": tk.StringVar(),
        }
        self.output_queue = queue.Queue()
        self.running = False

        self._configure_styles()
        self._build_layout()
        self._show_mode()
        self._poll_output()
        self.window.update_idletasks()
        minimum_height = max(620, self.window.winfo_reqheight() + 12)
        self.window.minsize(760, minimum_height)
        if self.window.winfo_height() < minimum_height:
            self.window.geometry(f"900x{minimum_height}")

    def _configure_styles(self):
        style = ttk.Style(self.window)
        style.configure(
            "Action.TButton",
            font=("TkDefaultFont", 11, "bold"),
            padding=(18, 12),
            foreground="#FFFFFF",
            background=ACCENT,
        )
        style.map(
            "Action.TButton",
            background=[("active", "#2858C5"), ("disabled", "#AEBBD1")],
            foreground=[("disabled", "#FFFFFF")],
        )

    def _build_layout(self):
        container = tk.Frame(self.window, bg=BACKGROUND, padx=42, pady=20)
        container.pack(fill="both", expand=True)

        header = tk.Frame(container, bg=BACKGROUND)
        header.pack(fill="x", pady=(0, 18))

        tk.Label(
            header,
            text="FILE WORKSPACE",
            font=("TkDefaultFont", 9, "bold"),
            fg=ACCENT,
            bg=BACKGROUND,
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Large File Splitter",
            font=("TkDefaultFont", 25, "bold"),
            fg=INK,
            bg=BACKGROUND,
        ).pack(anchor="w", pady=(3, 2))
        tk.Label(
            header,
            text="Split a large file into manageable parts, or rebuild it when you need it.",
            font=("TkDefaultFont", 11),
            fg=MUTED,
            bg=BACKGROUND,
        ).pack(anchor="w")

        tk.Label(
            container,
            text="What would you like to do?",
            font=("TkDefaultFont", 12, "bold"),
            fg=INK,
            bg=BACKGROUND,
        ).pack(anchor="w", pady=(0, 8))

        cards = tk.Frame(container, bg=BACKGROUND)
        cards.pack(fill="x", pady=(0, 16))
        cards.columnconfigure(0, weight=1, uniform="cards")
        cards.columnconfigure(1, weight=1, uniform="cards")

        self.split_card = self._make_mode_card(
            cards,
            column=0,
            value="split",
            title="Split a large file",
            description="Choose one file and a folder for its parts.",
        )
        self.join_card = self._make_mode_card(
            cards,
            column=1,
            value="join",
            title="Rebuild a file",
            description="Choose the folder with the parts and where to save the result.",
        )

        self.form = tk.Frame(
            container,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=24,
            pady=18,
        )
        self.form.pack(fill="x")

        self.form_title = tk.Label(
            self.form,
            text="",
            font=("TkDefaultFont", 14, "bold"),
            fg=INK,
            bg=SURFACE,
        )
        self.form_title.pack(anchor="w")
        self.form_description = tk.Label(
            self.form,
            text="",
            font=("TkDefaultFont", 10),
            fg=MUTED,
            bg=SURFACE,
        )
        self.form_description.pack(anchor="w", pady=(3, 14))

        self.source_row = self._make_path_row(self.form)
        self.source_row.pack(fill="x", pady=(0, 12))
        self.target_row = self._make_path_row(self.form)
        self.target_row.pack(fill="x")

        footer = tk.Frame(container, bg=BACKGROUND)
        footer.pack(fill="x", pady=(12, 0))

        self.status = tk.Label(
            footer,
            text="Select a source and destination to continue.",
            font=("TkDefaultFont", 10),
            fg=MUTED,
            bg=BACKGROUND,
        )
        self.status.pack(side="left", anchor="w", pady=6)

        self.action_button = ttk.Button(
            footer,
            text="Start splitting",
            style="Action.TButton",
            command=self._on_action,
            state="disabled",
        )
        self.action_button.pack(side="right")

        output_panel = tk.Frame(
            container,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        output_panel.pack(fill="both", expand=True, pady=(16, 0))
        tk.Label(
            output_panel,
            text="PROCESS OUTPUT",
            font=("TkDefaultFont", 9, "bold"),
            fg=MUTED,
            bg=SURFACE,
        ).pack(anchor="w", pady=(0, 8))
        self.output_console = ScrolledText(
            output_panel,
            height=8,
            wrap="word",
            state="disabled",
            font=("TkFixedFont", 9),
            bg="#111827",
            fg="#D7E0EE",
            insertbackground="#FFFFFF",
            relief="flat",
            padx=10,
            pady=8,
        )
        self.output_console.pack(fill="both", expand=True)

        for path in self.paths.values():
            path.trace_add("write", self._update_action_state)

    def _make_mode_card(self, parent, column, value, title, description):
        card = tk.Button(
            parent,
            text=f"{title}\n\n{description}",
            font=("TkDefaultFont", 11),
            justify="left",
            anchor="w",
            wraplength=330,
            padx=18,
            pady=13,
            relief="flat",
            bd=0,
            cursor="hand2",
            command=lambda: self._select_mode(value),
        )
        card.grid(
            row=0,
            column=column,
            sticky="nsew",
            padx=(0, 8) if column == 0 else (8, 0),
        )
        return card

    def _make_path_row(self, parent):
        row = tk.Frame(parent, bg=SURFACE)
        row.label = tk.Label(
            row,
            text="",
            font=("TkDefaultFont", 10, "bold"),
            fg=INK,
            bg=SURFACE,
        )
        row.label.pack(anchor="w", pady=(0, 7))

        controls = tk.Frame(row, bg=SURFACE)
        controls.pack(fill="x")
        row.entry = tk.Entry(
            controls,
            font=("TkDefaultFont", 10),
            relief="solid",
            bd=1,
            highlightthickness=0,
            textvariable=tk.StringVar(),
        )
        row.entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 10))
        row.browse = tk.Button(
            controls,
            text="Browse",
            font=("TkDefaultFont", 10, "bold"),
            fg=INK,
            bg="#F5F7FA",
            activebackground="#E8EDF5",
            relief="solid",
            bd=1,
            padx=15,
            pady=7,
            cursor="hand2",
        )
        row.browse.pack(side="right")
        return row

    def _select_mode(self, mode):
        self.mode.set(mode)
        self._show_mode()

    def _show_mode(self):
        is_split = self.mode.get() == "split"
        selected_bg = ACCENT_LIGHT
        unselected_bg = SURFACE

        self.split_card.configure(
            bg=selected_bg if is_split else unselected_bg,
            fg=ACCENT if is_split else INK,
            highlightthickness=1,
            highlightbackground=ACCENT if is_split else BORDER,
            activebackground=selected_bg,
        )
        self.join_card.configure(
            bg=selected_bg if not is_split else unselected_bg,
            fg=ACCENT if not is_split else INK,
            highlightthickness=1,
            highlightbackground=ACCENT if not is_split else BORDER,
            activebackground=selected_bg,
        )

        if is_split:
            self.form_title.configure(text="Split a large file")
            self.form_description.configure(
                text="Select the file you want to split and where to save the parts."
            )
            self.source_row.label.configure(text="Source file")
            self.source_row.entry.configure(
                textvariable=self.paths["split_source"]
            )
            self.source_row.browse.configure(command=self._browse_file)
            self.target_row.label.configure(text="Destination folder for split files")
            self.target_row.entry.configure(
                textvariable=self.paths["split_target"]
            )
            self.target_row.browse.configure(command=self._browse_split_folder)
            self.action_button.configure(text="Start splitting")
        else:
            self.form_title.configure(text="Rebuild the original file")
            self.form_description.configure(
                text="Select the folder containing the split files and where to save the result."
            )
            self.source_row.label.configure(text="Folder containing split files (the "+APP_WORKING_DIR+" folder)")
            self.source_row.entry.configure(
                textvariable=self.paths["join_source"]
            )
            self.source_row.browse.configure(command=self._browse_join_folder)
            self.target_row.label.configure(text="Destination folder for rebuilt file")
            self.target_row.entry.configure(
                textvariable=self.paths["join_target"]
            )
            self.target_row.browse.configure(command=self._browse_join_target)
            self.action_button.configure(text="Start rebuilding")

        self._update_action_state()

    def _browse_file(self):
        path = filedialog.askopenfilename(title="Select a file")
        if path:
            self.paths["split_source"].set(path)

    def _browse_split_folder(self):
        path = filedialog.askdirectory(title="Choose where to save split files")
        if path:
            self.paths["split_target"].set(path)

    def _browse_join_folder(self):
        path = filedialog.askdirectory(title="Choose the folder with split files")
        if path:
            self.paths["join_source"].set(path)

    def _browse_join_target(self):
        path = filedialog.askdirectory(title="Choose where to save the rebuilt file")
        if path:
            self.paths["join_target"].set(path)

    def _update_action_state(self, *_):
        prefix = "split" if self.mode.get() == "split" else "join"
        source = self.paths[f"{prefix}_source"].get().strip()
        target = self.paths[f"{prefix}_target"].get().strip()
        ready = bool(source and target)
        self.action_button.configure(
            state="normal" if ready and not self.running else "disabled"
        )
        if self.running:
            self.status.configure(text="Working... output is shown below.")
        elif ready:
            self.status.configure(text="Ready when you are.")
        else:
            self.status.configure(text="Select a source and destination to continue.")

    def _on_action(self):
        if not self.running and self.mode.get() == "split":
            source = self.paths["split_source"].get().strip()
            target = self.paths["split_target"].get().strip()
            if not source or not target:
                return

            self.running = True
            self.output_console.configure(state="normal")
            self.output_console.delete("1.0", "end")
            self.output_console.configure(state="disabled")
            self._append_output("Starting split operation...\n")
            self._update_action_state()

            def run_split():
                try:
                    splitter.main(
                        source,
                        target,
                        output_callback=lambda log: self.output_queue.put(
                            ("output", "["+log[0]+"]\t"+log[1]+"\n")
                        ),
                    )
                except Exception as error:
                    self.output_queue.put(("error", error))
                else:
                    self.output_queue.put(("finished", None))

            threading.Thread(target=run_split, daemon=True).start()
        elif not self.running and self.mode.get() == "join":
            # TODO: fix this block
            source = self.paths["join_source"].get().strip()
            target = self.paths["join_target"].get().strip()
            if not source or not target:
                return

            self.running = True
            self.output_console.configure(state="normal")
            self.output_console.delete("1.0", "end")
            self.output_console.configure(state="disabled")
            self._append_output("Starting merge operation...\n")
            self._update_action_state()

            def run_merge():
                try:
                    merger.main(
                        source,
                        target,
                        output_callback=lambda log: self.output_queue.put(
                            ("output", "["+log[0]+"]\t"+log[1]+"\n")
                        ),
                    )
                except Exception as error:
                    self.output_queue.put(("error", error))
                else:
                    self.output_queue.put(("finished", None))

            threading.Thread(target=run_merge, daemon=True).start()
            
    def _append_output(self, text):
        self.output_console.configure(state="normal")
        self.output_console.insert("end", text)
        self.output_console.see("end")
        self.output_console.configure(state="disabled")

    def _poll_output(self):
        try:
            while True:
                event, payload = self.output_queue.get_nowait()
                if event == "output":
                    self._append_output(payload)
                elif event == "finished":
                    self._append_output("\nOperation completed successfully.\n")
                    self.running = False
                    self._update_action_state()
                elif event == "error":
                    self._append_output(f"\nOperation failed: {payload}\n")
                    self.running = False
                    self._update_action_state()
                    messagebox.showerror(
                        "Operation failed",
                        str(payload),
                        parent=self.window,
                    )
        except queue.Empty:
            pass
        self.window.after(75, self._poll_output)

def main():
    window = tk.Tk()
    FileSplitterUI(window)
    window.mainloop()


if __name__ == "__main__":
    main()
