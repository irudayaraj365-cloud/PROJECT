"""
V46 Engine Component Embodiment, Engine Number & Serial Number Generator
Windows desktop app using Tkinter + SQLite.

Features:
- Automatic serial numbers (V46-0001, V46-0002, ...)
- UCC and LCC share the SAME serial number and group ID.
- SQLite persistent storage
- Add, search, edit, delete
- No component image option
- Export all records to PDF, Excel, Word

Install dependencies:
    py -m pip install pillow reportlab openpyxl python-docx
Run:
    py v46_component_serial_generator.py
"""

import os
import sqlite3
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "v46_data"
DB_PATH = DATA_DIR / "v46_components.db"

COMPONENTS = [
    "Crankcase - Upper", "Crankcase - Lower", "Crankshaft",
    "Cylinder Head - LH", "Cylinder Head - RH",
    "Cylinder Jacket - LH", "Cylinder Jacket - RH",
    "Connecting Rod", "Air Distributor", "Fuel Injection Pump (FIP)",
    "Booster Pump", "Oil Pump", "Water Pump", "Supercharger",
    "Main Oil Filter", "Centrifugal Oil Filter", "Injector Group",
    "High-Pressure Pipeline", "Inlet Manifold", "Exhaust Manifold",
    "Fuel Filter", "Breather", "Other Component"
]

def db_connect():
    # Ensure the database directory exists before SQLite tries to open the file.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    with db_connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS components (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id TEXT NOT NULL,
                serial_no TEXT NOT NULL,
                engine_number TEXT NOT NULL DEFAULT '',
                component_name TEXT NOT NULL,
                embodiment TEXT NOT NULL DEFAULT '',
                image_path TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)
        # Safe migration for existing databases created by earlier app versions.
        columns = {row["name"] for row in con.execute("PRAGMA table_info(components)").fetchall()}
        if "engine_number" not in columns:
            con.execute("ALTER TABLE components ADD COLUMN engine_number TEXT NOT NULL DEFAULT ''")
        con.execute("CREATE INDEX IF NOT EXISTS idx_components_serial ON components(serial_no)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_components_group ON components(group_id)")
        con.execute("""
            CREATE TABLE IF NOT EXISTS app_counter (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                next_number INTEGER NOT NULL
            )
        """)
        con.execute("INSERT OR IGNORE INTO app_counter(id, next_number) VALUES(1, 1)")

def next_serial_and_group():
    with db_connect() as con:
        row = con.execute("SELECT next_number FROM app_counter WHERE id=1").fetchone()
        number = int(row["next_number"])
        con.execute("UPDATE app_counter SET next_number=? WHERE id=1", (number + 1,))
    serial = f"V46-{number:04d}"
    group_id = f"G{number:06d}"
    return serial, group_id

def ensure_counter_after_existing():
    """Keep the next serial above any serials already present in the database."""
    with db_connect() as con:
        rows = con.execute("SELECT serial_no FROM components").fetchall()
        highest = 0
        for row in rows:
            value = row["serial_no"]
            if value.startswith("V46-"):
                try:
                    highest = max(highest, int(value.split("-")[1]))
                except (ValueError, IndexError):
                    pass
        current = con.execute("SELECT next_number FROM app_counter WHERE id=1").fetchone()["next_number"]
        if current <= highest:
            con.execute("UPDATE app_counter SET next_number=? WHERE id=1", (highest + 1,))

class V46App:
    def __init__(self, root):
        self.root = root
        self.root.title("V46 Engine Component Embodiment, Engine Number & Serial Number Generator")
        self.root.geometry("1240x760")
        self.root.minsize(1000, 620)
        self.selected_id = None
        self.search_var = tk.StringVar()
        self.name_var = tk.StringVar(value=COMPONENTS[0])
        self.engine_number_var = tk.StringVar()
        self.embodiment_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready. Data is saved locally in SQLite.")
        self._build_ui()
        self.refresh_table()

    def _build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Treeview", rowheight=26, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        header = ttk.Frame(self.root, padding=(12, 10))
        header.pack(fill="x")
        ttk.Label(header, text="V46 ENGINE COMPONENT REGISTER", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="Offline • SQLite • PDF / Excel / Word", foreground="#286090").pack(side="right")

        main = ttk.Panedwindow(self.root, orient="horizontal")
        main.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        left = ttk.Frame(main, padding=10)
        right = ttk.Frame(main, padding=10)
        main.add(left, weight=3)
        main.add(right, weight=2)

        search_frame = ttk.Frame(left)
        search_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(search_frame, text="Search:").pack(side="left")
        search = ttk.Entry(search_frame, textvariable=self.search_var)
        search.pack(side="left", fill="x", expand=True, padx=6)
        search.bind("<KeyRelease>", lambda _e: self.refresh_table())
        ttk.Button(search_frame, text="Clear", command=self.clear_search).pack(side="left")

        columns = ("serial", "engine", "name", "embodiment")
        self.tree = ttk.Treeview(left, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("serial", text="Serial Number")
        self.tree.heading("engine", text="Engine Number")
        self.tree.heading("name", text="Component")
        self.tree.heading("embodiment", text="Embodiment")
        self.tree.column("serial", width=120, anchor="w")
        self.tree.column("engine", width=125, anchor="w")
        self.tree.column("name", width=190, anchor="w")
        self.tree.column("embodiment", width=120, anchor="w")
        scroll_y = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.pack(fill="both", expand=True)
        scroll_y.place(in_=self.tree, relx=1.0, rely=0, relheight=1.0, anchor="ne")
        scroll_x.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda _e: self.load_selected_into_form())

        buttons = ttk.Frame(left)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text="New Component", command=self.clear_form).pack(side="left", padx=(0, 5))
        ttk.Button(buttons, text="Add Crankcase Pair", command=self.add_crankcase_pair).pack(side="left", padx=5)
        ttk.Button(buttons, text="Load Selected", command=self.load_selected_into_form).pack(side="left", padx=5)
        ttk.Button(buttons, text="Delete Selected", command=self.delete_selected).pack(side="left", padx=5)

        ttk.Label(right, text="Component details", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        form = ttk.Frame(right)
        form.pack(fill="x")
        ttk.Label(form, text="Component name").grid(row=0, column=0, sticky="w", pady=4)
        self.name_combo = ttk.Combobox(form, textvariable=self.name_var, values=COMPONENTS, width=35)
        self.name_combo.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Label(form, text="Engine Number").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.engine_number_var).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(form, text="Embodiment / part reference").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.embodiment_var).grid(row=2, column=1, sticky="ew", pady=4)
        form.columnconfigure(1, weight=1)

        ttk.Label(right, text="Notes / condition / location").pack(anchor="w", pady=(10, 3))
        self.notes_text = tk.Text(right, height=5, wrap="word", font=("Segoe UI", 9))
        self.notes_text.pack(fill="x")

        action_row = ttk.Frame(right)
        action_row.pack(fill="x", pady=(10, 0))
        ttk.Button(action_row, text="Add New Record", command=self.add_record).pack(side="left", padx=(0, 5))
        ttk.Button(action_row, text="Save Edit", command=self.update_record).pack(side="left", padx=5)

        exports = ttk.LabelFrame(self.root, text="Export register", padding=(10, 7))
        exports.pack(fill="x", padx=12, pady=(0, 8))
        ttk.Button(exports, text="Export PDF", command=self.export_pdf).pack(side="left", padx=4)
        ttk.Button(exports, text="Export Excel", command=self.export_excel).pack(side="left", padx=4)
        ttk.Button(exports, text="Export Word", command=self.export_word).pack(side="left", padx=4)
        ttk.Label(exports, text="Exports include the currently filtered records; clear Search to export all records.",
                  foreground="#555").pack(side="left", padx=12)

        ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w", padding=5).pack(fill="x", side="bottom")

    def set_status(self, text):
        self.status_var.set(text)

    def clear_search(self):
        self.search_var.set("")
        self.refresh_table()

    def get_notes(self):
        return self.notes_text.get("1.0", "end").strip()

    def set_notes(self, value):
        self.notes_text.delete("1.0", "end")
        self.notes_text.insert("1.0", value or "")

    def clear_form(self):
        self.selected_id = None
        self.name_var.set(COMPONENTS[0])
        self.engine_number_var.set("")
        self.embodiment_var.set("")
        self.set_notes("")
        self.tree.selection_remove(self.tree.selection())
        self.set_status("Form cleared. Add a new component or use Add Crankcase Pair.")

    def refresh_table(self):
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        query = self.search_var.get().strip()
        with db_connect() as con:
            if query:
                like = f"%{query}%"
                rows = con.execute("""
                    SELECT * FROM components
                    WHERE serial_no LIKE ? OR component_name LIKE ? OR engine_number LIKE ? OR embodiment LIKE ? OR notes LIKE ?
                    ORDER BY id DESC
                """, (like, like, like, like, like)).fetchall()
            else:
                rows = con.execute("SELECT * FROM components ORDER BY id DESC").fetchall()
        for row in rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                row["serial_no"], row["engine_number"], row["component_name"], row["embodiment"]
            ))
        self.set_status(f"{len(rows)} record(s) shown • Database: {DB_PATH}")

    def on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        self.selected_id = int(sel[0])
        with db_connect() as con:
            row = con.execute("SELECT * FROM components WHERE id=?", (self.selected_id,)).fetchone()

    def load_selected_into_form(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select a record", "Select a component row first.")
            return
        self.selected_id = int(sel[0])
        with db_connect() as con:
            row = con.execute("SELECT * FROM components WHERE id=?", (self.selected_id,)).fetchone()
        if not row:
            return
        self.name_var.set(row["component_name"])
        self.engine_number_var.set(row["engine_number"] or "")
        self.embodiment_var.set(row["embodiment"])
        self.set_notes(row["notes"])
        self.set_status(f"Loaded {row['serial_no']} into the form. Serial number is system-managed.")

    def add_record(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Missing component", "Enter or choose a component name.")
            return
        if name in ("Crankcase - Upper", "Crankcase - Lower"):
            messagebox.showinfo("Crankcase rule", "Use 'Add Crankcase Pair' so UCC and LCC receive the same serial number.")
            return
        serial, group_id = next_serial_and_group()
        with db_connect() as con:
            con.execute("""
                INSERT INTO components(group_id, serial_no, engine_number, component_name, embodiment, image_path, notes, created_at)
                VALUES(?,?,?,?,?,?,?,?)
            """, (group_id, serial, self.engine_number_var.get().strip(), name, self.embodiment_var.get().strip(), "",
                  self.get_notes(), datetime.now().isoformat(timespec="seconds")))
        self.refresh_table()
        self.clear_form()
        self.set_status(f"Added {name} with serial {serial}.")

    def add_crankcase_pair(self):
        """Create two rows atomically with exactly the same serial number and group ID."""
        serial, group_id = next_serial_and_group()
        engine_number = self.engine_number_var.get().strip()
        embodiment = self.embodiment_var.get().strip()
        notes = self.get_notes()
        now = datetime.now().isoformat(timespec="seconds")
        with db_connect() as con:
            con.executemany("""
                INSERT INTO components(group_id, serial_no, engine_number, component_name, embodiment, image_path, notes, created_at)
                VALUES(?,?,?,?,?,?,?,?)
            """, [
                (group_id, serial, engine_number, "Crankcase - Upper", embodiment, "", notes, now),
                (group_id, serial, engine_number, "Crankcase - Lower", embodiment, "", notes, now)
            ])
        self.refresh_table()
        self.clear_form()
        self.set_status(f"Crankcase pair created. UCC and LCC both use {serial}.")

    def update_record(self):
        if not self.selected_id:
            messagebox.showinfo("Select a record", "Select a row and click Load Selected before editing.")
            return
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Missing component", "Component name cannot be empty.")
            return
        with db_connect() as con:
            row = con.execute("SELECT * FROM components WHERE id=?", (self.selected_id,)).fetchone()
            if not row:
                messagebox.showerror("Not found", "The selected record no longer exists.")
                return
            # Keep a crankcase pair's names and shared serial rule intact.
            if row["component_name"] in ("Crankcase - Upper", "Crankcase - Lower"):
                if name not in ("Crankcase - Upper", "Crankcase - Lower"):
                    messagebox.showerror("Crankcase pair", "To protect the shared serial rule, crankcase rows cannot be renamed as another component.")
                    return
                con.execute("""
                    UPDATE components SET component_name=?, engine_number=?, embodiment=?, notes=? WHERE group_id=?
                """, (name, self.engine_number_var.get().strip(), self.embodiment_var.get().strip(), self.get_notes(), row["group_id"]))
            else:
                if name in ("Crankcase - Upper", "Crankcase - Lower"):
                    messagebox.showinfo("Crankcase rule", "Use 'Add Crankcase Pair' to create a matching UCC/LCC pair.")
                    return
                con.execute("""
                    UPDATE components SET component_name=?, engine_number=?, embodiment=?, notes=? WHERE id=?
                """, (name, self.engine_number_var.get().strip(), self.embodiment_var.get().strip(), self.get_notes(), self.selected_id))
        self.refresh_table()
        self.set_status("Changes saved. Serial numbers are system-managed and were not changed.")

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select a record", "Select a component row first.")
            return
        record_id = int(sel[0])
        with db_connect() as con:
            row = con.execute("SELECT * FROM components WHERE id=?", (record_id,)).fetchone()
        if not row:
            return
        is_crankcase = row["component_name"] in ("Crankcase - Upper", "Crankcase - Lower")
        target = "both UCC and LCC rows" if is_crankcase else "this component"
        if not messagebox.askyesno("Confirm delete", f"Delete {target} with serial {row['serial_no']}?"):
            return
        with db_connect() as con:
            if is_crankcase:
                con.execute("DELETE FROM components WHERE group_id=?", (row["group_id"],))
            else:
                con.execute("DELETE FROM components WHERE id=?", (record_id,))
        self.clear_form()
        self.refresh_table()
        self.set_status(f"Deleted {target}.")

    def get_visible_rows(self):
        query = self.search_var.get().strip()
        with db_connect() as con:
            if query:
                like = f"%{query}%"
                return con.execute("""
                    SELECT * FROM components
                    WHERE serial_no LIKE ? OR component_name LIKE ? OR engine_number LIKE ? OR embodiment LIKE ? OR notes LIKE ?
                    ORDER BY id
                """, (like, like, like, like, like)).fetchall()
            return con.execute("SELECT * FROM components ORDER BY id").fetchall()

    def ask_export_path(self, extension, title):
        return filedialog.asksaveasfilename(
            title=title, defaultextension=extension,
            filetypes=[(f"{extension.upper()} files", f"*{extension}"), ("All files", "*.*")]
        )

    def export_pdf(self):
        rows = self.get_visible_rows()
        if not rows:
            messagebox.showinfo("No records", "There are no records to export.")
            return
        path = self.ask_export_path(".pdf", "Export component register to PDF")
        if not path:
            return
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import landscape, A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.units import mm
            styles = getSampleStyleSheet()
            doc = SimpleDocTemplate(path, pagesize=landscape(A4), rightMargin=12*mm, leftMargin=12*mm,
                                    topMargin=12*mm, bottomMargin=12*mm)
            story = [Paragraph("V46 Engine Component Register", styles["Title"]),
                     Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles["Normal"]),
                     Spacer(1, 8)]
            data = [["Serial Number", "Engine Number", "Component", "Embodiment", "Notes"]]
            for row in rows:
                data.append([row["serial_no"], row["engine_number"], row["component_name"], row["embodiment"],
                             (row["notes"] or "")[:180]])
            table = Table(data, repeatRows=1, colWidths=[28*mm, 32*mm, 48*mm, 35*mm, 120*mm])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#24476b")),
                ("TEXTCOLOR", (0,0), (-1,0), colors.white),
                ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                ("FONTSIZE", (0,0), (-1,-1), 8),
                ("GRID", (0,0), (-1,-1), 0.35, colors.grey),
                ("VALIGN", (0,0), (-1,-1), "TOP"),
                ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#eef3f7")]),
                ("LEFTPADDING", (0,0), (-1,-1), 5), ("RIGHTPADDING", (0,0), (-1,-1), 5),
                ("TOPPADDING", (0,0), (-1,-1), 5), ("BOTTOMPADDING", (0,0), (-1,-1), 5),
            ]))
            story.append(table)
            doc.build(story)
            messagebox.showinfo("Export complete", f"PDF saved:\n{path}")
        except ImportError:
            messagebox.showerror("Missing package", "Install PDF support with:\npy -m pip install reportlab")
        except Exception as exc:
            messagebox.showerror("PDF export failed", str(exc))

    def export_excel(self):
        rows = self.get_visible_rows()
        if not rows:
            messagebox.showinfo("No records", "There are no records to export.")
            return
        path = self.ask_export_path(".xlsx", "Export component register to Excel")
        if not path:
            return
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter
            wb = Workbook()
            ws = wb.active
            ws.title = "V46 Components"
            headers = ["Serial Number", "Engine Number", "Component", "Embodiment", "Notes", "Created At", "Group ID"]
            ws.append(headers)
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="24476B")
                cell.alignment = Alignment(wrap_text=True)
            for row in rows:
                ws.append([row["serial_no"], row["engine_number"], row["component_name"], row["embodiment"],
                           row["notes"], row["created_at"], row["group_id"]])
            widths = [20, 22, 30, 25, 55, 22, 18]
            for i, width in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(i)].width = width
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            wb.save(path)
            messagebox.showinfo("Export complete", f"Excel file saved:\n{path}")
        except ImportError:
            messagebox.showerror("Missing package", "Install Excel support with:\npy -m pip install openpyxl")
        except Exception as exc:
            messagebox.showerror("Excel export failed", str(exc))

    def export_word(self):
        rows = self.get_visible_rows()
        if not rows:
            messagebox.showinfo("No records", "There are no records to export.")
            return
        path = self.ask_export_path(".docx", "Export component register to Word")
        if not path:
            return
        try:
            from docx import Document
            from docx.shared import Inches, Pt
            doc = Document()
            doc.add_heading("V46 Engine Component Register", 0)
            doc.add_paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
            table = doc.add_table(rows=1, cols=5)
            table.style = "Table Grid"
            for cell, text in zip(table.rows[0].cells, ["Serial Number", "Engine Number", "Component", "Embodiment", "Notes"]):
                cell.text = text
            for row in rows:
                cells = table.add_row().cells
                values = [row["serial_no"], row["engine_number"], row["component_name"], row["embodiment"],
                          (row["notes"] or "")[:250]]
                for cell, value in zip(cells, values):
                    cell.text = str(value)
            doc.save(path)
            messagebox.showinfo("Export complete", f"Word document saved:\n{path}")
        except ImportError:
            messagebox.showerror("Missing package", "Install Word support with:\npy -m pip install python-docx")
        except Exception as exc:
            messagebox.showerror("Word export failed", str(exc))


def main():
    init_db()
    ensure_counter_after_existing()
    root = tk.Tk()
    V46App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
