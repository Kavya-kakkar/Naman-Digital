#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hotel Booking System — Tkinter + SQLite
Features:
- Rooms: add/update/delete/list
- Guests: add/update/delete/list
- Bookings: create/list/cancel
- Availability: search rooms by date range (no overlap)
Author: You
"""

import sqlite3, os, sys
from datetime import datetime, date
import tkinter as tk
from tkinter import ttk, messagebox

DB_PATH = os.path.join(os.path.dirname(__file__), "hotel.db")

# ---------------------------
# Database layer
# ---------------------------
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS rooms(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        number TEXT UNIQUE NOT NULL,
        rtype TEXT NOT NULL,
        price REAL NOT NULL CHECK(price>=0)
    );

    CREATE TABLE IF NOT EXISTS guests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT,
        email TEXT
    );

    CREATE TABLE IF NOT EXISTS bookings(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
        guest_id INTEGER NOT NULL REFERENCES guests(id) ON DELETE CASCADE,
        check_in DATE NOT NULL,
        check_out DATE NOT NULL,
        status TEXT NOT NULL DEFAULT 'CONFIRMED' CHECK(status IN ('CONFIRMED','CANCELLED')),
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """)
    conn.commit()
    conn.close()

def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()

def overlaps(a_start, a_end, b_start, b_end):
    # overlap if NOT (a_end <= b_start OR a_start >= b_end)
    return not (a_end <= b_start or a_start >= b_end)

def room_available(room_id, check_in, check_out):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT check_in, check_out
        FROM bookings
        WHERE room_id=? AND status='CONFIRMED'
    """, (room_id,))
    for row in cur.fetchall():
        if overlaps(check_in, check_out, parse_date(row["check_in"]), parse_date(row["check_out"])):
            conn.close()
            return False
    conn.close()
    return True

# ---------------------------
# Tkinter App
# ---------------------------
class HotelApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Hotel Booking System")
        self.geometry("980x640")
        self.minsize(900, 600)

        self.style = ttk.Style(self)
        if "vista" in self.style.theme_names():
            self.style.theme_use("vista")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=8)

        self.dashboard_tab = ttk.Frame(nb)
        self.rooms_tab = ttk.Frame(nb)
        self.guests_tab = ttk.Frame(nb)
        self.bookings_tab = ttk.Frame(nb)
        self.avail_tab = ttk.Frame(nb)

        nb.add(self.dashboard_tab, text="Dashboard")
        nb.add(self.rooms_tab, text="Rooms")
        nb.add(self.guests_tab, text="Guests")
        nb.add(self.bookings_tab, text="Bookings")
        nb.add(self.avail_tab, text="Availability")

        self.build_dashboard()
        self.build_rooms()
        self.build_guests()
        self.build_bookings()
        self.build_availability()

        self.refresh_all()

    # ---------- Dashboard ----------
    def build_dashboard(self):
        frm = self.dashboard_tab
        frm.grid_columnconfigure((0,1,2), weight=1, uniform="dash")

        self.lbl_rooms = self._kpi_card(frm, 0, 0, "Total Rooms", "0")
        self.lbl_guests = self._kpi_card(frm, 0, 1, "Total Guests", "0")
        self.lbl_active = self._kpi_card(frm, 0, 2, "Active Bookings", "0")

        ttk.Separator(frm).grid(row=1, column=0, columnspan=3, sticky="ew", pady=12)

        # Recent bookings table
        cols = ("id","room","guest","check_in","check_out","status","created_at")
        self.tv_recent = ttk.Treeview(frm, columns=cols, show="headings", height=12)
        for c, w in zip(cols, (60,80,180,100,100,100,150)):
            self.tv_recent.heading(c, text=c.replace("_"," ").title())
            self.tv_recent.column(c, width=w, anchor="center")
        self.tv_recent.grid(row=2, column=0, columnspan=3, sticky="nsew")
        frm.grid_rowconfigure(2, weight=1)

    def _kpi_card(self, parent, r, c, title, value):
        card = ttk.Frame(parent, padding=16)
        card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
        parent.grid_columnconfigure(c, weight=1)
        ttk.Label(card, text=title, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        lbl = ttk.Label(card, text=value, font=("Segoe UI", 24, "bold"))
        lbl.pack(anchor="w")
        return lbl

    # ---------- Rooms ----------
    def build_rooms(self):
        frm = self.rooms_tab
        left = ttk.Frame(frm, padding=8)
        right = ttk.Frame(frm, padding=8)
        left.pack(side="left", fill="y")
        right.pack(side="left", fill="both", expand=True)

        # form
        ttk.Label(left, text="Room Number").pack(anchor="w")
        self.ent_room_no = ttk.Entry(left, width=24)
        self.ent_room_no.pack(anchor="w", pady=(0,8))

        ttk.Label(left, text="Type").pack(anchor="w")
        self.ent_room_type = ttk.Combobox(left, values=["Single","Double","Deluxe","Suite"], state="readonly")
        self.ent_room_type.set("Single")
        self.ent_room_type.pack(anchor="w", pady=(0,8))

        ttk.Label(left, text="Price (per night)").pack(anchor="w")
        self.ent_room_price = ttk.Entry(left, width=24)
        self.ent_room_price.pack(anchor="w", pady=(0,8))

        btns = ttk.Frame(left)
        btns.pack(pady=6, fill="x")
        ttk.Button(btns, text="Add", command=self.add_room).pack(side="left", expand=True, fill="x", padx=(0,4))
        ttk.Button(btns, text="Update", command=self.update_room).pack(side="left", expand=True, fill="x", padx=4)
        ttk.Button(btns, text="Delete", command=self.delete_room).pack(side="left", expand=True, fill="x", padx=(4,0))

        # table
        cols = ("id","number","type","price")
        self.tv_rooms = ttk.Treeview(right, columns=cols, show="headings")
        for c,w in zip(cols,(60,120,160,120)):
            self.tv_rooms.heading(c, text=c.title())
            self.tv_rooms.column(c, width=w, anchor="center")
        self.tv_rooms.pack(fill="both", expand=True)
        self.tv_rooms.bind("<<TreeviewSelect>>", self.on_select_room)

    def on_select_room(self, _):
        sel = self._selected(self.tv_rooms)
        if not sel: return
        self.ent_room_no.delete(0, tk.END)
        self.ent_room_no.insert(0, sel["number"])
        self.ent_room_type.set(sel["type"])
        self.ent_room_price.delete(0, tk.END)
        self.ent_room_price.insert(0, str(sel["price"]))

    def add_room(self):
        number = self.ent_room_no.get().strip()
        rtype = self.ent_room_type.get().strip()
        try:
            price = float(self.ent_room_price.get().strip())
        except:
            messagebox.showerror("Invalid", "Enter a valid price."); return
        if not number:
            messagebox.showerror("Invalid", "Room number is required."); return
        try:
            conn = get_conn()
            conn.execute("INSERT INTO rooms(number,rtype,price) VALUES(?,?,?)", (number,rtype,price))
            conn.commit(); conn.close()
            self.refresh_rooms()
            self.ent_room_no.delete(0, tk.END); self.ent_room_price.delete(0, tk.END)
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", "Room number already exists.")

    def update_room(self):
        sel = self._selected(self.tv_rooms)
        if not sel: messagebox.showinfo("Select", "Select a room first."); return
        number = self.ent_room_no.get().strip()
        rtype = self.ent_room_type.get().strip()
        try: price = float(self.ent_room_price.get().strip())
        except: messagebox.showerror("Invalid", "Enter a valid price."); return
        conn = get_conn()
        try:
            conn.execute("UPDATE rooms SET number=?, rtype=?, price=? WHERE id=?",
                         (number, rtype, price, sel["id"]))
            conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Duplicate", "Room number already exists.")
        finally:
            conn.close()
        self.refresh_rooms()

    def delete_room(self):
        sel = self._selected(self.tv_rooms)
        if not sel: messagebox.showinfo("Select", "Select a room first."); return
        if not messagebox.askyesno("Confirm", "Delete selected room?"): return
        conn = get_conn()
        try:
            conn.execute("DELETE FROM rooms WHERE id=?", (sel["id"],))
            conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Blocked", "Room has bookings; cannot delete.")
        finally:
            conn.close()
        self.refresh_rooms()

    # ---------- Guests ----------
    def build_guests(self):
        frm = self.guests_tab
        left = ttk.Frame(frm, padding=8); left.pack(side="left", fill="y")
        right = ttk.Frame(frm, padding=8); right.pack(side="left", fill="both", expand=True)

        ttk.Label(left, text="Name").pack(anchor="w")
        self.ent_guest_name = ttk.Entry(left, width=28); self.ent_guest_name.pack(anchor="w", pady=(0,8))
        ttk.Label(left, text="Phone").pack(anchor="w")
        self.ent_guest_phone = ttk.Entry(left, width=28); self.ent_guest_phone.pack(anchor="w", pady=(0,8))
        ttk.Label(left, text="Email").pack(anchor="w")
        self.ent_guest_email = ttk.Entry(left, width=28); self.ent_guest_email.pack(anchor="w", pady=(0,8))

        btns = ttk.Frame(left); btns.pack(fill="x", pady=6)
        ttk.Button(btns, text="Add", command=self.add_guest).pack(side="left", expand=True, fill="x", padx=(0,4))
        ttk.Button(btns, text="Update", command=self.update_guest).pack(side="left", expand=True, fill="x", padx=4)
        ttk.Button(btns, text="Delete", command=self.delete_guest).pack(side="left", expand=True, fill="x", padx=(4,0))

        cols=("id","name","phone","email")
        self.tv_guests = ttk.Treeview(right, columns=cols, show="headings")
        for c,w in zip(cols,(60,200,140,220)):
            self.tv_guests.heading(c, text=c.title())
            self.tv_guests.column(c, width=w, anchor="center")
        self.tv_guests.pack(fill="both", expand=True)
        self.tv_guests.bind("<<TreeviewSelect>>", self.on_select_guest)

    def on_select_guest(self, _):
        sel = self._selected(self.tv_guests)
        if not sel: return
        for e,val in [(self.ent_guest_name, sel["name"]), (self.ent_guest_phone, sel["phone"]), (self.ent_guest_email, sel["email"])]:
            e.delete(0, tk.END); e.insert(0, val if val is not None else "")

    def add_guest(self):
        name = self.ent_guest_name.get().strip()
        phone = self.ent_guest_phone.get().strip()
        email = self.ent_guest_email.get().strip()
        if not name:
            messagebox.showerror("Invalid","Name is required."); return
        conn = get_conn()
        conn.execute("INSERT INTO guests(name,phone,email) VALUES(?,?,?)", (name,phone,email))
        conn.commit(); conn.close()
        self.refresh_guests()
        self.ent_guest_name.delete(0, tk.END); self.ent_guest_phone.delete(0, tk.END); self.ent_guest_email.delete(0, tk.END)

    def update_guest(self):
        sel = self._selected(self.tv_guests)
        if not sel: messagebox.showinfo("Select", "Select a guest."); return
        name = self.ent_guest_name.get().strip()
        phone = self.ent_guest_phone.get().strip()
        email = self.ent_guest_email.get().strip()
        if not name:
            messagebox.showerror("Invalid","Name is required."); return
        conn = get_conn()
        conn.execute("UPDATE guests SET name=?, phone=?, email=? WHERE id=?", (name,phone,email,sel["id"]))
        conn.commit(); conn.close()
        self.refresh_guests()

    def delete_guest(self):
        sel = self._selected(self.tv_guests)
        if not sel: messagebox.showinfo("Select", "Select a guest."); return
        if not messagebox.askyesno("Confirm", "Delete selected guest?"): return
        conn = get_conn()
        try:
            conn.execute("DELETE FROM guests WHERE id=?", (sel["id"],))
            conn.commit()
        except sqlite3.IntegrityError:
            messagebox.showerror("Blocked", "Guest has bookings; cannot delete.")
        finally:
            conn.close()
        self.refresh_guests()

    # ---------- Bookings ----------
    def build_bookings(self):
        frm = self.bookings_tab
        top = ttk.Frame(frm, padding=8); top.pack(fill="x")
        mid = ttk.Frame(frm, padding=8); mid.pack(fill="x")
        bottom = ttk.Frame(frm, padding=8); bottom.pack(fill="both", expand=True)

        ttk.Label(top, text="Guest").grid(row=0, column=0, sticky="w")
        self.cb_guest = ttk.Combobox(top, state="readonly", width=40)
        self.cb_guest.grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(top, text="Room").grid(row=0, column=2, sticky="w")
        self.cb_room = ttk.Combobox(top, state="readonly", width=20)
        self.cb_room.grid(row=0, column=3, padx=6, pady=4)

        ttk.Label(mid, text="Check-in (YYYY-MM-DD)").grid(row=0, column=0, sticky="w")
        self.ent_in = ttk.Entry(mid, width=20); self.ent_in.grid(row=0, column=1, padx=6, pady=4)

        ttk.Label(mid, text="Check-out (YYYY-MM-DD)").grid(row=0, column=2, sticky="w")
        self.ent_out = ttk.Entry(mid, width=20); self.ent_out.grid(row=0, column=3, padx=6, pady=4)

        ttk.Button(mid, text="Create Booking", command=self.create_booking).grid(row=0, column=4, padx=6)
        ttk.Button(mid, text="Cancel Selected", command=self.cancel_booking).grid(row=0, column=5, padx=6)

        cols=("id","room","guest","check_in","check_out","status","created_at")
        self.tv_bookings = ttk.Treeview(bottom, columns=cols, show="headings")
        for c,w in zip(cols,(60,80,200,100,100,100,160)):
            self.tv_bookings.heading(c, text=c.replace("_"," ").title())
            self.tv_bookings.column(c, width=w, anchor="center")
        self.tv_bookings.pack(fill="both", expand=True)

    def create_booking(self):
        g_txt = self.cb_guest.get().strip()
        r_txt = self.cb_room.get().strip()
        if not g_txt or not r_txt:
            messagebox.showerror("Missing", "Select guest and room."); return
        try:
            ci = parse_date(self.ent_in.get().strip())
            co = parse_date(self.ent_out.get().strip())
        except:
            messagebox.showerror("Invalid", "Enter valid dates as YYYY-MM-DD."); return
        if ci >= co:
            messagebox.showerror("Invalid", "Check-out must be after check-in."); return

        guest_id = int(g_txt.split(" - ")[0])  # "id - name"
        room_id  = int(r_txt.split(" - ")[0])  # "id - number"

        if not room_available(room_id, ci, co):
            messagebox.showwarning("Unavailable", "Room is not available for the selected dates.")
            return

        conn = get_conn()
        conn.execute("""
            INSERT INTO bookings(room_id, guest_id, check_in, check_out, status)
            VALUES(?,?,?,?, 'CONFIRMED')
        """, (room_id, guest_id, ci.isoformat(), co.isoformat()))
        conn.commit(); conn.close()
        self.refresh_bookings()
        self.ent_in.delete(0, tk.END); self.ent_out.delete(0, tk.END)

    def cancel_booking(self):
        sel = self._selected(self.tv_bookings)
        if not sel: messagebox.showinfo("Select","Select a booking."); return
        if sel["status"] == "CANCELLED":
            messagebox.showinfo("Info", "Booking already cancelled."); return
        if not messagebox.askyesno("Confirm", "Cancel selected booking?"): return
        conn = get_conn()
        conn.execute("UPDATE bookings SET status='CANCELLED' WHERE id=?", (sel["id"],))
        conn.commit(); conn.close()
        self.refresh_bookings()

    # ---------- Availability ----------
    def build_availability(self):
        frm = self.avail_tab
        top = ttk.Frame(frm, padding=8); top.pack(fill="x")
        bottom = ttk.Frame(frm, padding=8); bottom.pack(fill="both", expand=True)

        ttk.Label(top, text="Check-in (YYYY-MM-DD)").grid(row=0,column=0, sticky="w")
        self.ent_ai = ttk.Entry(top, width=20); self.ent_ai.grid(row=0,column=1, padx=6, pady=4)
        ttk.Label(top, text="Check-out (YYYY-MM-DD)").grid(row=0,column=2, sticky="w")
        self.ent_ao = ttk.Entry(top, width=20); self.ent_ao.grid(row=0,column=3, padx=6, pady=4)
        ttk.Button(top, text="Search", command=self.search_availability).grid(row=0,column=4, padx=6)

        cols=("id","number","type","price")
        self.tv_avail = ttk.Treeview(bottom, columns=cols, show="headings")
        for c,w in zip(cols,(60,120,160,120)):
            self.tv_avail.heading(c, text=c.title())
            self.tv_avail.column(c, width=w, anchor="center")
        self.tv_avail.pack(fill="both", expand=True)

    def search_availability(self):
        try:
            ci = parse_date(self.ent_ai.get().strip())
            co = parse_date(self.ent_ao.get().strip())
        except:
            messagebox.showerror("Invalid", "Enter valid dates as YYYY-MM-DD."); return
        if ci >= co:
            messagebox.showerror("Invalid", "Check-out must be after check-in."); return

        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT id, number, rtype, price FROM rooms ORDER BY number ASC")
        rooms = cur.fetchall()
        conn.close()

        self._fill_tree(self.tv_avail, [
            (r["id"], r["number"], r["rtype"], r["price"])
            for r in rooms if room_available(r["id"], ci, co)
        ])

    # ---------- Helpers ----------
    def _fill_tree(self, tv, rows):
        tv.delete(*tv.get_children())
        for row in rows:
            tv.insert("", "end", values=row)

    def _selected(self, tv):
        sel = tv.selection()
        if not sel: return None
        vals = tv.item(sel[0], "values")
        # Map per table used
        if tv is self.tv_rooms:
            return {"id": int(vals[0]), "number": vals[1], "type": vals[2], "price": float(vals[3])}
        if tv is self.tv_guests:
            return {"id": int(vals[0]), "name": vals[1], "phone": vals[2], "email": vals[3]}
        if tv is self.tv_bookings or tv is self.tv_recent:
            return {
                "id": int(vals[0]),
                "room": vals[1], "guest": vals[2],
                "check_in": vals[3], "check_out": vals[4],
                "status": vals[5]
            }
        return None

    def refresh_rooms(self):
        conn = get_conn()
        rooms = conn.execute("SELECT id, number, rtype, price FROM rooms ORDER BY number").fetchall()
        conn.close()
        self._fill_tree(self.tv_rooms, [(r["id"], r["number"], r["rtype"], f"{r['price']:.2f}") for r in rooms])
        # For booking room selector
        self.cb_room["values"] = [f"{r['id']} - {r['number']} ({r['rtype']})" for r in rooms]

    def refresh_guests(self):
        conn = get_conn()
        guests = conn.execute("SELECT id, name, phone, email FROM guests ORDER BY name").fetchall()
        conn.close()
        self._fill_tree(self.tv_guests, [(g["id"], g["name"], g["phone"], g["email"]) for g in guests])
        # For booking guest selector
        self.cb_guest["values"] = [f"{g['id']} - {g['name']}" for g in guests]

    def refresh_bookings(self):
        q = """
        SELECT b.id, r.number AS room, g.name AS guest, b.check_in, b.check_out, b.status, b.created_at
        FROM bookings b
        JOIN rooms r ON r.id=b.room_id
        JOIN guests g ON g.id=b.guest_id
        ORDER BY b.created_at DESC
        """
        conn = get_conn()
        rows = conn.execute(q).fetchall()
        conn.close()
        data = [(r["id"], r["room"], r["guest"], r["check_in"], r["check_out"], r["status"], r["created_at"]) for r in rows]
        self._fill_tree(self.tv_bookings, data)
        self._fill_tree(self.tv_recent, data[:15])  # dashboard recent slice
        self.refresh_kpis()

    def refresh_kpis(self):
        conn = get_conn()
        rooms = conn.execute("SELECT COUNT(*) c FROM rooms").fetchone()["c"]
        guests = conn.execute("SELECT COUNT(*) c FROM guests").fetchone()["c"]
        active = conn.execute("SELECT COUNT(*) c FROM bookings WHERE status='CONFIRMED'").fetchone()["c"]
        conn.close()
        self.lbl_rooms.config(text=str(rooms))
        self.lbl_guests.config(text=str(guests))
        self.lbl_active.config(text=str(active))

    def refresh_all(self):
        self.refresh_rooms()
        self.refresh_guests()
        self.refresh_bookings()

# ---------------------------
# Main
# ---------------------------
def main():
    init_db()
    app = HotelApp()
    app.mainloop()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        messagebox.showerror("Fatal Error", str(e))
        sys.exit(1)
