#!/usr/bin/env python3
# -- coding: utf-8 --
"""
Task Manager Desktop App (Tkinter + SQLite)
Features:
- Add, Edit, Delete tasks
- Mark task as Completed
- Persist data in SQLite (tasks.db)
- Search & filter by text, status, priority
- Sort by clicking table headers
- Overdue / Due Soon highlighting
- Simple reminder popup on startup

Run: python task_manager_app.py
"""

import sqlite3
from datetime import datetime, date, timedelta
import tkinter as tk
from tkinter import ttk, messagebox

DB_FILE = "tasks.db"

PRIORITIES = ["Low", "Medium", "High"]
STATUSES = ["Pending", "In Progress", "Completed"]

def iso_today():
    return date.today().isoformat()

def parse_date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except Exception:
        return None

class TaskDB:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                due_date TEXT,
                priority TEXT CHECK(priority in ('Low','Medium','High')),
                status TEXT CHECK(status in ('Pending','In Progress','Completed')) NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        self.conn.commit()

    def add_task(self, title, description, due_date, priority, status="Pending"):
        now = datetime.utcnow().isoformat(timespec="seconds")
        cur = self.conn.cursor()
        cur.execute("""
            INSERT INTO tasks (title, description, due_date, priority, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (title, description, due_date, priority, status, now, now))
        self.conn.commit()
        return cur.lastrowid

    def update_task(self, task_id, title, description, due_date, priority, status):
        now = datetime.utcnow().isoformat(timespec="seconds")
        self.conn.execute("""
            UPDATE tasks SET title=?, description=?, due_date=?, priority=?, status=?, updated_at=?
            WHERE id=?
        """, (title, description, due_date, priority, status, now, task_id))
        self.conn.commit()

    def delete_task(self, task_id):
        self.conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        self.conn.commit()

    def mark_completed(self, task_id):
        now = datetime.utcnow().isoformat(timespec="seconds")
        self.conn.execute("""
            UPDATE tasks SET status='Completed', updated_at=? WHERE id=?
        """, (now, task_id))
        self.conn.commit()

    def fetch_tasks(self, search_text="", status_filter="All", priority_filter="All", order_by=("due_date", "ASC")):
        q = "SELECT * FROM tasks WHERE 1=1"
        params = []
        if search_text:
            q += " AND (title LIKE ? OR description LIKE ?)"
            like = f"%{search_text}%"
            params.extend([like, like])
        if status_filter != "All":
            q += " AND status = ?"
            params.append(status_filter)
        if priority_filter != "All":
            q += " AND priority = ?"
            params.append(priority_filter)
        col, direction = order_by
        allowed_cols = {"id","title","due_date","priority","status","created_at","updated_at"}
        if col not in allowed_cols:
            col = "due_date"
        direction = "DESC" if str(direction).upper().startswith("D") else "ASC"
        q += f" ORDER BY CASE WHEN {col} IS NULL OR {col} = '' THEN 1 ELSE 0 END, {col} {direction}"
        cur = self.conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()

    def counts_for_reminder(self):
        today = date.today()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
              SUM(CASE WHEN status!='Completed' AND due_date!='' AND due_date < ? THEN 1 ELSE 0 END) AS overdue,
              SUM(CASE WHEN status!='Completed' AND due_date=? THEN 1 ELSE 0 END) AS due_today
            FROM tasks
        """, (today.isoformat(), today.isoformat()))
        row = cur.fetchone()
        return (row[0] or 0, row[1] or 0)

class TaskManagerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Task Manager")
        self.geometry("980x620")
        self.minsize(900, 580)
        self.db = TaskDB()
        self.sort_state = ("due_date", "ASC")
        self._build_ui()
        self._load_tasks()
        self._reminder_popup()

    # ---------- UI ----------
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Top: Filters/Search
        filter_frame = ttk.Frame(self, padding=(10, 10, 10, 5))
        filter_frame.grid(row=0, column=0, sticky="ew")
        filter_frame.columnconfigure(6, weight=1)

        ttk.Label(filter_frame, text="Search:").grid(row=0, column=0, padx=(0, 4))
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(filter_frame, textvariable=self.search_var, width=30)
        search_entry.grid(row=0, column=1, padx=(0, 10))
        search_entry.bind("<Return>", lambda e: self._load_tasks())

        ttk.Label(filter_frame, text="Status:").grid(row=0, column=2, padx=(0, 4))
        self.status_filter = tk.StringVar(value="All")
        ttk.Combobox(filter_frame, textvariable=self.status_filter, values=["All"] + STATUSES, width=14, state="readonly").grid(row=0, column=3, padx=(0, 10))

        ttk.Label(filter_frame, text="Priority:").grid(row=0, column=4, padx=(0, 4))
        self.priority_filter = tk.StringVar(value="All")
        ttk.Combobox(filter_frame, textvariable=self.priority_filter, values=["All"] + PRIORITIES, width=12, state="readonly").grid(row=0, column=5, padx=(0, 10))

        ttk.Button(filter_frame, text="Apply", command=self._load_tasks).grid(row=0, column=6, sticky="w")
        ttk.Button(filter_frame, text="Clear", command=self._clear_filters).grid(row=0, column=7, padx=(8,0))

        # Center: Table
        table_frame = ttk.Frame(self, padding=(10, 5, 10, 10))
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("id", "title", "due_date", "priority", "status", "updated_at")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.grid(row=0, column=0, sticky="nsew")

        # Scrollbars
        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        headings = {
            "id": "ID",
            "title": "Title",
            "due_date": "Due Date (YYYY-MM-DD)",
            "priority": "Priority",
            "status": "Status",
            "updated_at": "Last Updated (UTC)"
        }
        widths = {
            "id": 50, "title": 320, "due_date": 140, "priority": 90, "status": 120, "updated_at": 180
        }
        for col in columns:
            self.tree.heading(col, text=headings[col], command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=widths[col], anchor="w")

        # Row tags for coloring
        self.tree.tag_configure("overdue", foreground="red")
        self.tree.tag_configure("due_soon", foreground="orange")
        self.tree.tag_configure("completed", foreground="green")

        # Right: Actions
        btn_frame = ttk.Frame(table_frame)
        btn_frame.grid(row=0, column=2, sticky="ns", padx=(8,0))
        for i in range(8):
            btn_frame.rowconfigure(i, weight=0)
        ttk.Button(btn_frame, text="Add New", command=self._open_form_add, width=16).grid(row=0, column=0, pady=(0,6))
        ttk.Button(btn_frame, text="Edit Selected", command=self._open_form_edit, width=16).grid(row=1, column=0, pady=6)
        ttk.Button(btn_frame, text="Mark Completed", command=self._mark_completed, width=16).grid(row=2, column=0, pady=6)
        ttk.Button(btn_frame, text="Delete", command=self._delete_selected, width=16).grid(row=3, column=0, pady=6)
        ttk.Separator(btn_frame, orient="horizontal").grid(row=4, column=0, sticky="ew", pady=8)
        ttk.Button(btn_frame, text="Refresh", command=self._load_tasks, width=16).grid(row=5, column=0, pady=6)
        ttk.Button(btn_frame, text="Quit", command=self.destroy, width=16).grid(row=6, column=0, pady=(6,0))

    def _clear_filters(self):
        self.search_var.set("")
        self.status_filter.set("All")
        self.priority_filter.set("All")
        self._load_tasks()

    # ---------- Data loading & sorting ----------
    def _sort_by(self, col):
        current_col, current_dir = self.sort_state
        if current_col == col:
            new_dir = "DESC" if current_dir == "ASC" else "ASC"
        else:
            new_dir = "ASC"
        self.sort_state = (col, new_dir)
        self._load_tasks()

    def _load_tasks(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        search_text = self.search_var.get().strip()
        rows = self.db.fetch_tasks(
            search_text=search_text,
            status_filter=self.status_filter.get(),
            priority_filter=self.priority_filter.get(),
            order_by=self.sort_state
        )
        today = date.today()
        for r in rows:
            tags = []
            due = parse_date(r["due_date"]) if r["due_date"] else None
            if r["status"] == "Completed":
                tags.append("completed")
            else:
                if due:
                    if due < today:
                        tags.append("overdue")
                    elif due <= today + timedelta(days=1):
                        tags.append("due_soon")
            values = (r["id"], r["title"], r["due_date"] or "", r["priority"] or "", r["status"], r["updated_at"])
            self.tree.insert("", "end", iid=str(r["id"]), values=values, tags=tags)

    def _get_selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("No selection", "Please select a task first.")
            return None
        return int(sel[0])

    # ---------- Task operations ----------
    def _mark_completed(self):
        task_id = self._get_selected_id()
        if not task_id:
            return
        self.db.mark_completed(task_id)
        self._load_tasks()

    def _delete_selected(self):
        task_id = self._get_selected_id()
        if not task_id:
            return
        if messagebox.askyesno("Confirm Delete", "Delete the selected task? This cannot be undone."):
            self.db.delete_task(task_id)
            self._load_tasks()

    # ---------- Forms ----------
    def _open_form_add(self):
        TaskForm(self, mode="add")

    def _open_form_edit(self):
        task_id = self._get_selected_id()
        if not task_id:
            return
        item = self.tree.item(str(task_id))
        vals = item["values"]
        data = {
            "id": vals[0],
            "title": vals[1],
            "due_date": vals[2],
            "priority": vals[3] or "Medium",
            "status": vals[4],
            "description": self._fetch_description(vals[0])
        }
        TaskForm(self, mode="edit", initial=data)

    def _fetch_description(self, task_id):
        cur = self.db.conn.cursor()
        cur.execute("SELECT description FROM tasks WHERE id=?", (task_id,))
        row = cur.fetchone()
        return row["description"] or ""

    # ---------- Reminder ----------
    def _reminder_popup(self):
        overdue, due_today = self.db.counts_for_reminder()
        if overdue or due_today:
            parts = []
            if overdue:
                parts.append(f"{overdue} overdue")
            if due_today:
                parts.append(f"{due_today} due today")
            msg = "You have " + " and ".join(parts) + "."
            messagebox.showwarning("Task Reminder", msg)

class TaskForm(tk.Toplevel):
    def __init__(self, parent: TaskManagerApp, mode="add", initial=None):
        super().__init__(parent)
        self.parent = parent
        self.mode = mode
        self.initial = initial or {}
        self.title("Add Task" if mode == "add" else f"Edit Task #{self.initial.get('id')}")
        self.geometry("520x470")
        self.resizable(False, False)
        self._build_form()
        if mode == "edit":
            self._fill_initial()

    def _build_form(self):
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        # Title
        ttk.Label(frm, text="Title *").grid(row=0, column=0, sticky="w")
        self.title_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.title_var, width=48).grid(row=1, column=0, columnspan=2, sticky="w")

        # Description
        ttk.Label(frm, text="Description").grid(row=2, column=0, sticky="w", pady=(8,0))
        self.desc_txt = tk.Text(frm, width=52, height=7, wrap="word")
        self.desc_txt.grid(row=3, column=0, columnspan=2, sticky="w")

        # Due date
        ttk.Label(frm, text="Due Date (YYYY-MM-DD)").grid(row=4, column=0, sticky="w", pady=(8,0))
        self.due_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.due_var, width=20).grid(row=5, column=0, sticky="w")

        # Priority
        ttk.Label(frm, text="Priority").grid(row=4, column=1, sticky="w", pady=(8,0))
        self.pri_var = tk.StringVar(value="Medium")
        ttk.Combobox(frm, textvariable=self.pri_var, values=PRIORITIES, width=16, state="readonly").grid(row=5, column=1, sticky="w")

        # Status
        ttk.Label(frm, text="Status").grid(row=6, column=0, sticky="w", pady=(8,0))
        self.status_var = tk.StringVar(value="Pending")
        ttk.Combobox(frm, textvariable=self.status_var, values=STATUSES, width=16, state="readonly").grid(row=7, column=0, sticky="w")

        # Buttons
        btns = ttk.Frame(frm)
        btns.grid(row=8, column=0, columnspan=2, sticky="e", pady=(16,0))
        ttk.Button(btns, text="Cancel", command=self.destroy).grid(row=0, column=0, padx=(0,8))
        action_text = "Add Task" if self.mode == "add" else "Save Changes"
        ttk.Button(btns, text=action_text, command=self._on_submit).grid(row=0, column=1)

    def _fill_initial(self):
        self.title_var.set(self.initial.get("title",""))
        self.desc_txt.insert("1.0", self.initial.get("description",""))
        self.due_var.set(self.initial.get("due_date",""))
        self.pri_var.set(self.initial.get("priority","Medium") or "Medium")
        self.status_var.set(self.initial.get("status","Pending"))

    def _on_submit(self):
        title = self.title_var.get().strip()
        if not title:
            messagebox.showerror("Validation", "Title is required.")
            return

        due_str = self.due_var.get().strip()
        if due_str and not parse_date(due_str):
            messagebox.showerror("Validation", "Due date must be YYYY-MM-DD (e.g., {}).".format(iso_today()))
            return

        desc = self.desc_txt.get("1.0", "end").strip()
        pri = self.pri_var.get()
        status = self.status_var.get()

        if self.mode == "add":
            self.parent.db.add_task(title, desc, due_str, pri, status)
            messagebox.showinfo("Task Added", "Task has been added successfully.")
        else:
            task_id = self.initial.get("id")
            self.parent.db.update_task(task_id, title, desc, due_str, pri, status)
            messagebox.showinfo("Task Updated", "Task changes saved.")

        self.parent._load_tasks()
        self.destroy()
        
if __name__ == "__main__":
    app = TaskManagerApp()
    app.mainloop()
