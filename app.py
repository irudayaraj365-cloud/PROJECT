"""V46 Engine Stripping Verification Register

Offline Windows desktop app using Tkinter + SQLite.
Compares the register/expected engine number and embodiment value with the
numbers recorded during engine stripping. Data is stored in a local database.

Run: py v46_stripping_verification.py
"""
from pathlib import Path
import csv
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "v46_stripping_data"
DB_PATH = DATA_DIR / "stripping_verification.db"


def connect_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with connect_db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_checked TEXT NOT NULL,
                component TEXT NOT NULL,
                expected_engine_no TEXT NOT NULL,
                stripped_engine_no TEXT NOT NULL,
                expected_embodiment TEXT NOT NULL,
                stripped_embodiment TEXT NOT NULL,
                engine_result TEXT NOT NULL,
                embodiment_result TEXT NOT NULL,
                overall_result TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)


def normalized(value):
    """Ignore letter case and spaces/hyphens for comparison."""
    return "".join(ch for ch in (value or "").upper() if ch.isalnum())


def compare_values(expected, actual):
    if not expected.strip() or not actual.strip():
        return "NOT ENTERED"
    return "MATCH" if normalized(expected) == normalized(actual) else "MISMATCH"


class VerificationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("V46 Engine Stripping Verification")
        self.root.geometry("1360x790")
        self.root.minsize(1050, 650)
        self.selected_id = None
        self.search_var = tk.StringVar()
        self.date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.component_var = tk.StringVar()
        self.expected_engine_var = tk.StringVar()
        self.stripped_engine_var = tk.StringVar()
        self.expected_emb_var = tk.StringVar()
        self.stripped_emb_var = tk.StringVar()
        self.engine_result_var = tk.StringVar(value="Not checked")
        self.emb_result_var = tk.StringVar(value="Not checked")
        self.overall_result_var = tk.StringVar(value="Enter values and click Verify")
        self.status_var = tk.StringVar(value="Ready. Records are saved locally.")
        self.build_ui()
        self.refresh_table()

    def build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Treeview", rowheight=25, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        header = ttk.Frame(self.root, padding=12)
        header.pack(fill="x")
        ttk.Label(header, text="ENGINE STRIPPING VERIFICATION REGISTER", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="Offline • SQLite • Compare and record", foreground="#245a81").pack(side="right")

        main = ttk.Panedwindow(self.root, orient="horizontal")
        main.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        left = ttk.Frame(main, padding=8)
        right = ttk.Frame(main, padding=12)
        main.add(left, weight=3)
        main.add(right, weight=2)

        search_row = ttk.Frame(left)
        search_row.pack(fill="x", pady=(0, 8))
        ttk.Label(search_row, text="Search:").pack(side="left")
        ent = ttk.Entry(search_row, textvariable=self.search_var)
        ent.pack(side="left", fill="x", expand=True, padx=6)
        ent.bind("<KeyRelease>", lambda _e: self.refresh_table())
        ttk.Button(search_row, text="Clear", command=self.clear_search).pack(side="left")

        cols = ("date", "component", "expected_engine", "stripped_engine", "expected_emb", "stripped_emb", "engine_result", "emb_result", "overall")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        headings = {
            "date": "Date", "component": "Component", "expected_engine": "Register Engine No.",
            "stripped_engine": "Stripped Engine No.", "expected_emb": "Register Embodiment",
            "stripped_emb": "Stripped Embodiment", "engine_result": "Engine No. Check",
            "emb_result": "Embodiment Check", "overall": "Overall Result"
        }
        widths = {"date": 88, "component": 145, "expected_engine": 130, "stripped_engine": 130,
                  "expected_emb": 130, "stripped_emb": 130, "engine_result": 105, "emb_result": 110, "overall": 100}
        for col in cols:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], minwidth=80, anchor="w")
        self.tree.tag_configure("match", background="#e7f5e8")
        self.tree.tag_configure("mismatch", background="#ffe8e8")
        self.tree.tag_configure("incomplete", background="#fff5d9")
        scroll_y = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(left, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.tree.pack(fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        row = ttk.Frame(left)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="New / Clear Form", command=self.clear_form).pack(side="left", padx=(0, 5))
        ttk.Button(row, text="Load Selected", command=self.load_selected).pack(side="left", padx=5)
        ttk.Button(row, text="Delete Selected", command=self.delete_selected).pack(side="left", padx=5)

        ttk.Label(right, text="Stripping check details", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        form = ttk.Frame(right)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self.add_field(form, 0, "Date checked (YYYY-MM-DD)", self.date_var)
        self.add_field(form, 1, "Component / Part", self.component_var)
        self.add_field(form, 2, "Register / Expected Engine Number", self.expected_engine_var)
        self.add_field(form, 3, "Engine Number found during stripping", self.stripped_engine_var)
        self.add_field(form, 4, "Register / Expected Embodiment Value", self.expected_emb_var)
        self.add_field(form, 5, "Embodiment Value found during stripping", self.stripped_emb_var)

        ttk.Button(right, text="VERIFY VALUES", command=self.verify).pack(fill="x", pady=(12, 8), ipady=5)
        result_box = ttk.LabelFrame(right, text="Verification result", padding=10)
        result_box.pack(fill="x")
        ttk.Label(result_box, text="Engine number:").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=3)
        ttk.Label(result_box, textvariable=self.engine_result_var, font=("Segoe UI", 10, "bold")).grid(row=0, column=1, sticky="w", pady=3)
        ttk.Label(result_box, text="Embodiment value:").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=3)
        ttk.Label(result_box, textvariable=self.emb_result_var, font=("Segoe UI", 10, "bold")).grid(row=1, column=1, sticky="w", pady=3)
        ttk.Label(result_box, text="Overall:").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=3)
        ttk.Label(result_box, textvariable=self.overall_result_var, font=("Segoe UI", 11, "bold")).grid(row=2, column=1, sticky="w", pady=3)

        ttk.Label(right, text="Notes / observed condition",).pack(anchor="w", pady=(10, 3))
        self.notes_text = tk.Text(right, height=4, wrap="word", font=("Segoe UI", 9))
        self.notes_text.pack(fill="x")
        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="Save New Check", command=self.save_new).pack(side="left", padx=(0, 5))
        ttk.Button(actions, text="Update Selected", command=self.update_selected).pack(side="left", padx=5)

        export_frame = ttk.LabelFrame(self.root, text="Export", padding=8)
        export_frame.pack(fill="x", padx=12, pady=(0, 8))
        ttk.Button(export_frame, text="Export CSV / Excel-compatible", command=self.export_csv).pack(side="left", padx=4)
        ttk.Label(export_frame, text="CSV opens in Microsoft Excel. Search filters the visible register and export.", foreground="#555").pack(side="left", padx=10)
        ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w", padding=5).pack(fill="x", side="bottom")

    @staticmethod
    def add_field(parent, row, label, variable):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=5, padx=(0, 8))
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=5)

    def set_status(self, text):
        self.status_var.set(text)

    def verify(self, show_popup=False):
        er = compare_values(self.expected_engine_var.get(), self.stripped_engine_var.get())
        br = compare_values(self.expected_emb_var.get(), self.stripped_emb_var.get())
        self.engine_result_var.set(er)
        self.emb_result_var.set(br)
        if "NOT ENTERED" in (er, br):
            overall = "INCOMPLETE"
        elif er == "MATCH" and br == "MATCH":
            overall = "MATCH — BOTH VALUES SAME"
        else:
            overall = "MISMATCH — CHECK REQUIRED"
        self.overall_result_var.set(overall)
        if show_popup:
            messagebox.showinfo("Verification result", f"Engine number: {er}\nEmbodiment value: {br}\n\n{overall}")
        return er, br, overall

    def form_values(self):
        er, br, overall = self.verify()
        return (self.date_var.get().strip(), self.component_var.get().strip(),
                self.expected_engine_var.get().strip(), self.stripped_engine_var.get().strip(),
                self.expected_emb_var.get().strip(), self.stripped_emb_var.get().strip(),
                er, br, overall, self.notes_text.get("1.0", "end").strip())

    def validate(self, values):
        if not values[0] or not values[1] or not values[2] or not values[3] or not values[4] or not values[5]:
            messagebox.showwarning("Missing values", "Please enter date, component, both engine numbers, and both embodiment values.")
            return False
        return True

    def save_new(self):
        values = self.form_values()
        if not self.validate(values):
            return
        with connect_db() as con:
            con.execute("""INSERT INTO checks
                (date_checked, component, expected_engine_no, stripped_engine_no,
                 expected_embodiment, stripped_embodiment, engine_result, embodiment_result,
                 overall_result, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (*values, datetime.now().isoformat(timespec="seconds")))
        self.refresh_table()
        self.set_status("Verification saved.")
        messagebox.showinfo("Saved", "Verification record saved successfully.")
        self.clear_form(keep_date=True)

    def update_selected(self):
        if self.selected_id is None:
            messagebox.showwarning("Select record", "Select a record in the table first.")
            return
        values = self.form_values()
        if not self.validate(values):
            return
        with connect_db() as con:
            con.execute("""UPDATE checks SET date_checked=?, component=?, expected_engine_no=?,
                stripped_engine_no=?, expected_embodiment=?, stripped_embodiment=?, engine_result=?,
                embodiment_result=?, overall_result=?, notes=? WHERE id=?""", (*values, self.selected_id))
        self.refresh_table()
        self.set_status("Selected record updated.")

    def refresh_table(self):
        query = self.search_var.get().strip()
        for item in self.tree.get_children():
            self.tree.delete(item)
        with connect_db() as con:
            if query:
                pattern = f"%{query}%"
                rows = con.execute("""SELECT * FROM checks WHERE component LIKE ? OR expected_engine_no LIKE ?
                    OR stripped_engine_no LIKE ? OR expected_embodiment LIKE ? OR stripped_embodiment LIKE ?
                    OR overall_result LIKE ? ORDER BY id DESC""", (pattern, pattern, pattern, pattern, pattern, pattern)).fetchall()
            else:
                rows = con.execute("SELECT * FROM checks ORDER BY id DESC").fetchall()
        for r in rows:
            tag = "match" if r["overall_result"].startswith("MATCH") else ("mismatch" if r["overall_result"].startswith("MISMATCH") else "incomplete")
            self.tree.insert("", "end", iid=str(r["id"]), values=(r["date_checked"], r["component"], r["expected_engine_no"],
                r["stripped_engine_no"], r["expected_embodiment"], r["stripped_embodiment"], r["engine_result"],
                r["embodiment_result"], r["overall_result"]), tags=(tag,))
        self.set_status(f"Showing {len(rows)} record(s). Database: {DB_PATH}")

    def on_select(self, _event=None):
        selected = self.tree.selection()
        if selected:
            self.selected_id = int(selected[0])

    def load_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Select record", "Select a record in the table first.")
            return
        self.selected_id = int(selected[0])
        with connect_db() as con:
            r = con.execute("SELECT * FROM checks WHERE id=?", (self.selected_id,)).fetchone()
        if not r:
            return
        self.date_var.set(r["date_checked"])
        self.component_var.set(r["component"])
        self.expected_engine_var.set(r["expected_engine_no"])
        self.stripped_engine_var.set(r["stripped_engine_no"])
        self.expected_emb_var.set(r["expected_embodiment"])
        self.stripped_emb_var.set(r["stripped_embodiment"])
        self.engine_result_var.set(r["engine_result"])
        self.emb_result_var.set(r["embodiment_result"])
        self.overall_result_var.set(r["overall_result"])
        self.notes_text.delete("1.0", "end")
        self.notes_text.insert("1.0", r["notes"] or "")
        self.set_status(f"Loaded record #{self.selected_id} for review/edit.")

    def delete_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Select record", "Select a record in the table first.")
            return
        record_id = int(selected[0])
        if not messagebox.askyesno("Confirm delete", "Delete the selected verification record? This cannot be undone."):
            return
        with connect_db() as con:
            con.execute("DELETE FROM checks WHERE id=?", (record_id,))
        self.selected_id = None
        self.refresh_table()
        self.set_status("Selected record deleted.")

    def clear_form(self, keep_date=False):
        self.selected_id = None
        if not keep_date:
            self.date_var.set(datetime.now().strftime("%Y-%m-%d"))
        self.component_var.set("")
        self.expected_engine_var.set("")
        self.stripped_engine_var.set("")
        self.expected_emb_var.set("")
        self.stripped_emb_var.set("")
        self.engine_result_var.set("Not checked")
        self.emb_result_var.set("Not checked")
        self.overall_result_var.set("Enter values and click Verify")
        self.notes_text.delete("1.0", "end")
        for item in self.tree.selection():
            self.tree.selection_remove(item)

    def clear_search(self):
        self.search_var.set("")
        self.refresh_table()

    def export_csv(self):
        query = self.search_var.get().strip()
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")], initialfile="V46_Stripping_Verification.csv")
        if not path:
            return
        with connect_db() as con:
            if query:
                p = f"%{query}%"
                rows = con.execute("""SELECT date_checked, component, expected_engine_no, stripped_engine_no,
                    expected_embodiment, stripped_embodiment, engine_result, embodiment_result, overall_result, notes
                    FROM checks WHERE component LIKE ? OR expected_engine_no LIKE ? OR stripped_engine_no LIKE ?
                    OR expected_embodiment LIKE ? OR stripped_embodiment LIKE ? OR overall_result LIKE ? ORDER BY id DESC""",
                    (p, p, p, p, p, p)).fetchall()
            else:
                rows = con.execute("""SELECT date_checked, component, expected_engine_no, stripped_engine_no,
                    expected_embodiment, stripped_embodiment, engine_result, embodiment_result, overall_result, notes
                    FROM checks ORDER BY id DESC""").fetchall()
        headers = ["Date", "Component", "Register Engine Number", "Stripped Engine Number", "Register Embodiment", "Stripped Embodiment", "Engine Number Result", "Embodiment Result", "Overall Result", "Notes"]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for r in rows:
                writer.writerow(list(r))
        messagebox.showinfo("Export complete", f"Exported {len(rows)} record(s) to:\n{path}")


def main():
    init_db()
    root = tk.Tk()
    VerificationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
