import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime, date
import hashlib
import csv
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import os

class DatabaseManager:
    def __init__(self):
        self.db_name = "inventory.db"
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_name)
        cursor = conn.cursor()
        
        # Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Products table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                category TEXT,
                price REAL NOT NULL,
                quantity INTEGER NOT NULL,
                min_stock_level INTEGER DEFAULT 10,
                supplier TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Transactions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                transaction_type TEXT NOT NULL, -- 'IN' or 'OUT'
                quantity INTEGER NOT NULL,
                price REAL,
                total_amount REAL,
                user_id INTEGER,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products (id),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        
        # Create default admin user
        cursor.execute("SELECT COUNT(*) FROM users WHERE username = 'admin'")
        if cursor.fetchone()[0] == 0:
            admin_password = hashlib.sha256("admin123".encode()).hexdigest()
            cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                         ("admin", admin_password, "admin"))
        
        conn.commit()
        conn.close()
    
    def get_connection(self):
        return sqlite3.connect(self.db_name)

class AuthSystem:
    def __init__(self, db_manager):
        self.db_manager = db_manager
        self.current_user = None
    
    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()
    
    def authenticate(self, username, password):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        hashed_password = self.hash_password(password)
        cursor.execute("SELECT id, username, role FROM users WHERE username = ? AND password = ?",
                      (username, hashed_password))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            self.current_user = {
                'id': user[0],
                'username': user[1],
                'role': user[2]
            }
            return True
        return False
    
    def register_user(self, username, password, role='user'):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        try:
            hashed_password = self.hash_password(password)
            cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                         (username, hashed_password, role))
            conn.commit()
            conn.close()
            return True
        except sqlite3.IntegrityError:
            conn.close()
            return False
    
    def logout(self):
        self.current_user = None

class ProductManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
    
    def add_product(self, name, description, category, price, quantity, min_stock_level, supplier):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO products (name, description, category, price, quantity, min_stock_level, supplier)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (name, description, category, price, quantity, min_stock_level, supplier))
        
        conn.commit()
        conn.close()
    
    def get_all_products(self):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM products ORDER BY name")
        products = cursor.fetchall()
        conn.close()
        return products
    
    def update_product(self, product_id, name, description, category, price, quantity, min_stock_level, supplier):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE products 
            SET name=?, description=?, category=?, price=?, quantity=?, 
                min_stock_level=?, supplier=?, updated_at=CURRENT_TIMESTAMP
            WHERE id=?
        """, (name, description, category, price, quantity, min_stock_level, supplier, product_id))
        
        conn.commit()
        conn.close()
    
    def delete_product(self, product_id):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM products WHERE id=?", (product_id,))
        conn.commit()
        conn.close()
    
    def get_low_stock_products(self):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM products WHERE quantity <= min_stock_level")
        products = cursor.fetchall()
        conn.close()
        return products
    
    def update_stock(self, product_id, quantity_change, transaction_type):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        if transaction_type == 'IN':
            cursor.execute("UPDATE products SET quantity = quantity + ? WHERE id = ?", 
                         (quantity_change, product_id))
        elif transaction_type == 'OUT':
            cursor.execute("UPDATE products SET quantity = quantity - ? WHERE id = ?", 
                         (quantity_change, product_id))
        
        conn.commit()
        conn.close()

class TransactionManager:
    def __init__(self, db_manager):
        self.db_manager = db_manager
    
    def add_transaction(self, product_id, transaction_type, quantity, price, user_id, notes=""):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        total_amount = quantity * price
        cursor.execute("""
            INSERT INTO transactions (product_id, transaction_type, quantity, price, total_amount, user_id, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (product_id, transaction_type, quantity, price, total_amount, user_id, notes))
        
        conn.commit()
        conn.close()
    
    def get_all_transactions(self):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT t.id, p.name, t.transaction_type, t.quantity, t.price, 
                   t.total_amount, u.username, t.notes, t.created_at
            FROM transactions t
            JOIN products p ON t.product_id = p.id
            JOIN users u ON t.user_id = u.id
            ORDER BY t.created_at DESC
        """)
        
        transactions = cursor.fetchall()
        conn.close()
        return transactions
    
    def get_transactions_by_date_range(self, start_date, end_date):
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT t.id, p.name, t.transaction_type, t.quantity, t.price, 
                   t.total_amount, u.username, t.notes, t.created_at
            FROM transactions t
            JOIN products p ON t.product_id = p.id
            JOIN users u ON t.user_id = u.id
            WHERE DATE(t.created_at) BETWEEN ? AND ?
            ORDER BY t.created_at DESC
        """, (start_date, end_date))
        
        transactions = cursor.fetchall()
        conn.close()
        return transactions

class ReportGenerator:
    def __init__(self, db_manager):
        self.db_manager = db_manager
    
    def generate_inventory_report(self, filename):
        """Generate PDF inventory report"""
        doc = SimpleDocTemplate(filename, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            alignment=1  # Center alignment
        )
        story.append(Paragraph("Inventory Report", title_style))
        story.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Get products data
        conn = self.db_manager.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name, category, quantity, price, min_stock_level, supplier FROM products ORDER BY name")
        products = cursor.fetchall()
        conn.close()
        
        # Create table
        data = [['Product Name', 'Category', 'Quantity', 'Price ($)', 'Min Stock', 'Supplier']]
        for product in products:
            data.append([str(item) if item is not None else '' for item in product])
        
        table = Table(data, colWidths=[2*inch, 1.5*inch, 1*inch, 1*inch, 1*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(table)
        doc.build(story)
    
    def generate_transaction_report(self, filename, start_date=None, end_date=None):
        """Generate PDF transaction report"""
        doc = SimpleDocTemplate(filename, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            spaceAfter=30,
            alignment=1
        )
        story.append(Paragraph("Transaction Report", title_style))
        
        date_range = ""
        if start_date and end_date:
            date_range = f"Period: {start_date} to {end_date}"
        else:
            date_range = "All Transactions"
        
        story.append(Paragraph(date_range, styles['Normal']))
        story.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Get transactions data
        if start_date and end_date:
            transactions = TransactionManager(self.db_manager).get_transactions_by_date_range(start_date, end_date)
        else:
            transactions = TransactionManager(self.db_manager).get_all_transactions()
        
        # Create table
        data = [['Product', 'Type', 'Quantity', 'Price ($)', 'Total ($)', 'User', 'Date']]
        for transaction in transactions:
            data.append([
                transaction[1], transaction[2], str(transaction[3]),
                f"{transaction[4]:.2f}", f"{transaction[5]:.2f}",
                transaction[6], transaction[8][:10]  # Date only
            ])
        
        table = Table(data, colWidths=[1.8*inch, 0.8*inch, 1*inch, 1*inch, 1*inch, 1*inch, 1.4*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(table)
        doc.build(story)
    
    def export_to_csv(self, data, filename, headers):
        """Export data to CSV file"""
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(headers)
            writer.writerows(data)

class InventoryGUI:
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.auth_system = AuthSystem(self.db_manager)
        self.product_manager = ProductManager(self.db_manager)
        self.transaction_manager = TransactionManager(self.db_manager)
        self.report_generator = ReportGenerator(self.db_manager)
        
        self.root = tk.Tk()
        self.root.title("Inventory Management System")
        self.root.geometry("1200x800")
        self.root.configure(bg='#f0f0f0')
        
        self.current_frame = None
        self.show_login_screen()
    
    def clear_frame(self):
        if self.current_frame:
            self.current_frame.destroy()
    
    def show_login_screen(self):
        self.clear_frame()
        self.current_frame = tk.Frame(self.root, bg='#f0f0f0')
        self.current_frame.pack(expand=True, fill='both')
        
        # Login form
        login_frame = tk.Frame(self.current_frame, bg='white', padx=40, pady=40)
        login_frame.place(relx=0.5, rely=0.5, anchor='center')
        
        tk.Label(login_frame, text="Inventory Management System", font=('Arial', 24, 'bold'), bg='white').pack(pady=20)
        tk.Label(login_frame, text="Login", font=('Arial', 18), bg='white').pack(pady=10)
        
        tk.Label(login_frame, text="Username:", bg='white').pack(anchor='w')
        self.username_entry = tk.Entry(login_frame, width=30, font=('Arial', 12))
        self.username_entry.pack(pady=5)
        
        tk.Label(login_frame, text="Password:", bg='white').pack(anchor='w')
        self.password_entry = tk.Entry(login_frame, width=30, show='*', font=('Arial', 12))
        self.password_entry.pack(pady=5)
        
        tk.Button(login_frame, text="Login", command=self.login, bg='#4CAF50', fg='white', 
                 font=('Arial', 12), width=20).pack(pady=10)
        tk.Button(login_frame, text="Register", command=self.show_register_screen, bg='#2196F3', fg='white',
                 font=('Arial', 12), width=20).pack(pady=5)
        
        # Default credentials info
        info_frame = tk.Frame(login_frame, bg='white')
        info_frame.pack(pady=20)
        tk.Label(info_frame, text="Default Admin Credentials:", font=('Arial', 10, 'bold'), bg='white').pack()
        tk.Label(info_frame, text="Username: admin", font=('Arial', 9), bg='white').pack()
        tk.Label(info_frame, text="Password: admin123", font=('Arial', 9), bg='white').pack()
    
    def show_register_screen(self):
        self.clear_frame()
        self.current_frame = tk.Frame(self.root, bg='#f0f0f0')
        self.current_frame.pack(expand=True, fill='both')
        
        # Register form
        register_frame = tk.Frame(self.current_frame, bg='white', padx=40, pady=40)
        register_frame.place(relx=0.5, rely=0.5, anchor='center')
        
        tk.Label(register_frame, text="Register New User", font=('Arial', 18), bg='white').pack(pady=20)
        
        tk.Label(register_frame, text="Username:", bg='white').pack(anchor='w')
        self.reg_username_entry = tk.Entry(register_frame, width=30, font=('Arial', 12))
        self.reg_username_entry.pack(pady=5)
        
        tk.Label(register_frame, text="Password:", bg='white').pack(anchor='w')
        self.reg_password_entry = tk.Entry(register_frame, width=30, show='*', font=('Arial', 12))
        self.reg_password_entry.pack(pady=5)
        
        tk.Label(register_frame, text="Role:", bg='white').pack(anchor='w')
        self.role_var = tk.StringVar(value='user')
        role_frame = tk.Frame(register_frame, bg='white')
        role_frame.pack(pady=5)
        tk.Radiobutton(role_frame, text="User", variable=self.role_var, value='user', bg='white').pack(side='left')
        tk.Radiobutton(role_frame, text="Admin", variable=self.role_var, value='admin', bg='white').pack(side='left')
        
        button_frame = tk.Frame(register_frame, bg='white')
        button_frame.pack(pady=20)
        tk.Button(button_frame, text="Register", command=self.register, bg='#4CAF50', fg='white',
                 font=('Arial', 12), width=15).pack(side='left', padx=5)
        tk.Button(button_frame, text="Back to Login", command=self.show_login_screen, bg='#f44336', fg='white',
                 font=('Arial', 12), width=15).pack(side='left', padx=5)
    
    def login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        
        if self.auth_system.authenticate(username, password):
            self.show_main_screen()
        else:
            messagebox.showerror("Login Failed", "Invalid username or password")
    
    def register(self):
        username = self.reg_username_entry.get()
        password = self.reg_password_entry.get()
        role = self.role_var.get()
        
        if not username or not password:
            messagebox.showerror("Error", "Please fill all fields")
            return
        
        if self.auth_system.register_user(username, password, role):
            messagebox.showinfo("Success", "User registered successfully!")
            self.show_login_screen()
        else:
            messagebox.showerror("Error", "Username already exists")
    
    def show_main_screen(self):
        self.clear_frame()
        self.current_frame = tk.Frame(self.root, bg='#f0f0f0')
        self.current_frame.pack(expand=True, fill='both')
        
        # Header
        header_frame = tk.Frame(self.current_frame, bg='#2c3e50', height=60)
        header_frame.pack(fill='x')
        header_frame.pack_propagate(False)
        
        tk.Label(header_frame, text=f"Welcome, {self.auth_system.current_user['username']} ({self.auth_system.current_user['role']})", 
                font=('Arial', 14, 'bold'), bg='#2c3e50', fg='white').pack(side='left', padx=20, pady=15)
        
        tk.Button(header_frame, text="Logout", command=self.logout, bg='#e74c3c', fg='white',
                 font=('Arial', 10)).pack(side='right', padx=20, pady=15)
        
        # Main content
        main_frame = tk.Frame(self.current_frame, bg='#f0f0f0')
        main_frame.pack(expand=True, fill='both', padx=20, pady=20)
        
        # Notebook for tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(expand=True, fill='both')
        
        # Products tab
        self.products_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.products_frame, text="Products")
        self.setup_products_tab()
        
        # Transactions tab
        self.transactions_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.transactions_frame, text="Transactions")
        self.setup_transactions_tab()
        
        # Reports tab
        self.reports_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.reports_frame, text="Reports")
        self.setup_reports_tab()
        
        # Stock alerts tab
        self.alerts_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.alerts_frame, text="Stock Alerts")
        self.setup_alerts_tab()
    
    def setup_products_tab(self):
        # Product form frame
        form_frame = tk.LabelFrame(self.products_frame, text="Add/Edit Product", padx=10, pady=10)
        form_frame.pack(fill='x', padx=10, pady=5)
        
        # Form fields
        fields_frame = tk.Frame(form_frame)
        fields_frame.pack(fill='x')
        
        # Left column
        left_frame = tk.Frame(fields_frame)
        left_frame.pack(side='left', fill='both', expand=True)
        
        tk.Label(left_frame, text="Name:").grid(row=0, column=0, sticky='w', padx=5, pady=2)
        self.product_name_entry = tk.Entry(left_frame, width=30)
        self.product_name_entry.grid(row=0, column=1, padx=5, pady=2)
        
        tk.Label(left_frame, text="Description:").grid(row=1, column=0, sticky='w', padx=5, pady=2)
        self.product_desc_entry = tk.Entry(left_frame, width=30)
        self.product_desc_entry.grid(row=1, column=1, padx=5, pady=2)
        
        tk.Label(left_frame, text="Category:").grid(row=2, column=0, sticky='w', padx=5, pady=2)
        self.product_category_entry = tk.Entry(left_frame, width=30)
        self.product_category_entry.grid(row=2, column=1, padx=5, pady=2)
        
        tk.Label(left_frame, text="Supplier:").grid(row=3, column=0, sticky='w', padx=5, pady=2)
        self.product_supplier_entry = tk.Entry(left_frame, width=30)
        self.product_supplier_entry.grid(row=3, column=1, padx=5, pady=2)
        
        # Right column
        right_frame = tk.Frame(fields_frame)
        right_frame.pack(side='right', fill='both', expand=True)
        
        tk.Label(right_frame, text="Price:").grid(row=0, column=0, sticky='w', padx=5, pady=2)
        self.product_price_entry = tk.Entry(right_frame, width=30)
        self.product_price_entry.grid(row=0, column=1, padx=5, pady=2)
        
        tk.Label(right_frame, text="Quantity:").grid(row=1, column=0, sticky='w', padx=5, pady=2)
        self.product_quantity_entry = tk.Entry(right_frame, width=30)
        self.product_quantity_entry.grid(row=1, column=1, padx=5, pady=2)
        
        tk.Label(right_frame, text="Min Stock Level:").grid(row=2, column=0, sticky='w', padx=5, pady=2)
        self.product_min_stock_entry = tk.Entry(right_frame, width=30)
        self.product_min_stock_entry.grid(row=2, column=1, padx=5, pady=2)
        
        # Buttons
        button_frame = tk.Frame(form_frame)
        button_frame.pack(fill='x', pady=10)
        
        tk.Button(button_frame, text="Add Product", command=self.add_product, bg='#4CAF50', fg='white').pack(side='left', padx=5)
        tk.Button(button_frame, text="Update Product", command=self.update_product, bg='#ff9800', fg='white').pack(side='left', padx=5)
        tk.Button(button_frame, text="Delete Product", command=self.delete_product, bg='#f44336', fg='white').pack(side='left', padx=5)
        tk.Button(button_frame, text="Clear Fields", command=self.clear_product_fields, bg='#9e9e9e', fg='white').pack(side='left', padx=5)
        
        # Products list
        list_frame = tk.LabelFrame(self.products_frame, text="Products List", padx=10, pady=10)
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview
        columns = ('ID', 'Name', 'Category', 'Price', 'Quantity', 'Min Stock', 'Supplier')
        self.products_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.products_tree.heading(col, text=col)
            self.products_tree.column(col, width=100)
        
        # Scrollbars
        v_scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.products_tree.yview)
        h_scrollbar = ttk.Scrollbar(list_frame, orient='horizontal', command=self.products_tree.xview)
        self.products_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        self.products_tree.grid(row=0, column=0, sticky='nsew')
        v_scrollbar.grid(row=0, column=1, sticky='ns')
        h_scrollbar.grid(row=1, column=0, sticky='ew')
        
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)
        
        # Bind selection event
        self.products_tree.bind('<<TreeviewSelect>>', self.on_product_select)
        
        self.refresh_products_list()
    
    def setup_transactions_tab(self):
        # Transaction form frame
        form_frame = tk.LabelFrame(self.transactions_frame, text="Add Transaction", padx=10, pady=10)
        form_frame.pack(fill='x', padx=10, pady=5)
        
        # Form fields
        fields_frame = tk.Frame(form_frame)
        fields_frame.pack(fill='x')
        
        tk.Label(fields_frame, text="Product:").grid(row=0, column=0, sticky='w', padx=5, pady=2)
        self.transaction_product_combo = ttk.Combobox(fields_frame, width=30, state='readonly')
        self.transaction_product_combo.grid(row=0, column=1, padx=5, pady=2)
        
        tk.Label(fields_frame, text="Type:").grid(row=0, column=2, sticky='w', padx=5, pady=2)
        self.transaction_type_combo = ttk.Combobox(fields_frame, values=['IN', 'OUT'], width=15, state='readonly')
        self.transaction_type_combo.grid(row=0, column=3, padx=5, pady=2)
        
        tk.Label(fields_frame, text="Quantity:").grid(row=1, column=0, sticky='w', padx=5, pady=2)
        self.transaction_quantity_entry = tk.Entry(fields_frame, width=30)
        self.transaction_quantity_entry.grid(row=1, column=1, padx=5, pady=2)
        
        tk.Label(fields_frame, text="Price:").grid(row=1, column=2, sticky='w', padx=5, pady=2)
        self.transaction_price_entry = tk.Entry(fields_frame, width=15)
        self.transaction_price_entry.grid(row=1, column=3, padx=5, pady=2)
        
        tk.Label(fields_frame, text="Notes:").grid(row=2, column=0, sticky='w', padx=5, pady=2)
        self.transaction_notes_entry = tk.Entry(fields_frame, width=50)
        self.transaction_notes_entry.grid(row=2, column=1, columnspan=3, padx=5, pady=2, sticky='ew')
        
        # Buttons
        button_frame = tk.Frame(form_frame)
        button_frame.pack(fill='x', pady=10)
        
        tk.Button(button_frame, text="Add Transaction", command=self.add_transaction, bg='#4CAF50', fg='white').pack(side='left', padx=5)
        tk.Button(button_frame, text="Refresh Products", command=self.refresh_transaction_products, bg='#2196F3', fg='white').pack(side='left', padx=5)
        tk.Button(button_frame, text="Clear Fields", command=self.clear_transaction_fields, bg='#9e9e9e', fg='white').pack(side='left', padx=5)
        
        # Transactions list
        list_frame = tk.LabelFrame(self.transactions_frame, text="Transactions History", padx=10, pady=10)
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview
        columns = ('ID', 'Product', 'Type', 'Quantity', 'Price', 'Total', 'User', 'Date')
        self.transactions_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.transactions_tree.heading(col, text=col)
            self.transactions_tree.column(col, width=100)
        
        # Scrollbars
        v_scrollbar2 = ttk.Scrollbar(list_frame, orient='vertical', command=self.transactions_tree.yview)
        h_scrollbar2 = ttk.Scrollbar(list_frame, orient='horizontal', command=self.transactions_tree.xview)
        self.transactions_tree.configure(yscrollcommand=v_scrollbar2.set, xscrollcommand=h_scrollbar2.set)
        
        self.transactions_tree.grid(row=0, column=0, sticky='nsew')
        v_scrollbar2.grid(row=0, column=1, sticky='ns')
        h_scrollbar2.grid(row=1, column=0, sticky='ew')
        
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)
        
        self.refresh_transactions_list()
        self.refresh_transaction_products()
    
    def setup_reports_tab(self):
        # Report generation frame
        report_frame = tk.LabelFrame(self.reports_frame, text="Generate Reports", padx=10, pady=10)
        report_frame.pack(fill='x', padx=10, pady=5)
        
        # Inventory report section
        inventory_frame = tk.Frame(report_frame)
        inventory_frame.pack(fill='x', pady=5)
        
        tk.Label(inventory_frame, text="Inventory Reports:", font=('Arial', 12, 'bold')).pack(anchor='w')
        button_frame1 = tk.Frame(inventory_frame)
        button_frame1.pack(fill='x', pady=5)
        
        tk.Button(button_frame1, text="Generate PDF Report", command=self.generate_inventory_pdf, 
                 bg='#4CAF50', fg='white', width=20).pack(side='left', padx=5)
        tk.Button(button_frame1, text="Export to CSV", command=self.export_inventory_csv, 
                 bg='#2196F3', fg='white', width=20).pack(side='left', padx=5)
        
        # Transaction report section
        transaction_frame = tk.Frame(report_frame)
        transaction_frame.pack(fill='x', pady=5)
        
        tk.Label(transaction_frame, text="Transaction Reports:", font=('Arial', 12, 'bold')).pack(anchor='w')
        
        date_frame = tk.Frame(transaction_frame)
        date_frame.pack(fill='x', pady=5)
        
        tk.Label(date_frame, text="Start Date:").pack(side='left', padx=5)
        self.start_date_entry = tk.Entry(date_frame, width=12)
        self.start_date_entry.pack(side='left', padx=5)
        self.start_date_entry.insert(0, str(date.today()))
        
        tk.Label(date_frame, text="End Date:").pack(side='left', padx=5)
        self.end_date_entry = tk.Entry(date_frame, width=12)
        self.end_date_entry.pack(side='left', padx=5)
        self.end_date_entry.insert(0, str(date.today()))
        
        button_frame2 = tk.Frame(transaction_frame)
        button_frame2.pack(fill='x', pady=5)
        
        tk.Button(button_frame2, text="Generate PDF Report", command=self.generate_transaction_pdf, 
                 bg='#4CAF50', fg='white', width=20).pack(side='left', padx=5)
        tk.Button(button_frame2, text="Export to CSV", command=self.export_transaction_csv, 
                 bg='#2196F3', fg='white', width=20).pack(side='left', padx=5)
        
        # Statistics frame
        stats_frame = tk.LabelFrame(self.reports_frame, text="Inventory Statistics", padx=10, pady=10)
        stats_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.stats_text = tk.Text(stats_frame, height=10, wrap='word')
        stats_scrollbar = ttk.Scrollbar(stats_frame, orient='vertical', command=self.stats_text.yview)
        self.stats_text.configure(yscrollcommand=stats_scrollbar.set)
        
        self.stats_text.pack(side='left', fill='both', expand=True)
        stats_scrollbar.pack(side='right', fill='y')
        
        tk.Button(stats_frame, text="Refresh Statistics", command=self.refresh_statistics, 
                 bg='#ff9800', fg='white').pack(pady=5)
        
        self.refresh_statistics()
    
    def setup_alerts_tab(self):
        # Low stock alerts
        alerts_frame = tk.LabelFrame(self.alerts_frame, text="Low Stock Alerts", padx=10, pady=10)
        alerts_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Alert controls
        control_frame = tk.Frame(alerts_frame)
        control_frame.pack(fill='x', pady=5)
        
        tk.Button(control_frame, text="Refresh Alerts", command=self.refresh_stock_alerts, 
                 bg='#f44336', fg='white').pack(side='left', padx=5)
        
        # Alerts list
        columns = ('Product Name', 'Current Stock', 'Min Stock Level', 'Status')
        self.alerts_tree = ttk.Treeview(alerts_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.alerts_tree.heading(col, text=col)
            self.alerts_tree.column(col, width=150)
        
        # Scrollbars
        v_scrollbar3 = ttk.Scrollbar(alerts_frame, orient='vertical', command=self.alerts_tree.yview)
        h_scrollbar3 = ttk.Scrollbar(alerts_frame, orient='horizontal', command=self.alerts_tree.xview)
        self.alerts_tree.configure(yscrollcommand=v_scrollbar3.set, xscrollcommand=h_scrollbar3.set)
        
        self.alerts_tree.pack(side='left', fill='both', expand=True, pady=5)
        v_scrollbar3.pack(side='right', fill='y', pady=5)
        
        self.refresh_stock_alerts()
    
    # Product management methods
    def add_product(self):
        try:
            name = self.product_name_entry.get()
            description = self.product_desc_entry.get()
            category = self.product_category_entry.get()
            price = float(self.product_price_entry.get())
            quantity = int(self.product_quantity_entry.get())
            min_stock = int(self.product_min_stock_entry.get())
            supplier = self.product_supplier_entry.get()
            
            if not name:
                messagebox.showerror("Error", "Product name is required")
                return
            
            self.product_manager.add_product(name, description, category, price, quantity, min_stock, supplier)
            messagebox.showinfo("Success", "Product added successfully!")
            self.clear_product_fields()
            self.refresh_products_list()
            self.refresh_transaction_products()
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numeric values for price, quantity, and min stock")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    def update_product(self):
        selected = self.products_tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a product to update")
            return
        
        try:
            product_id = self.products_tree.item(selected[0])['values'][0]
            name = self.product_name_entry.get()
            description = self.product_desc_entry.get()
            category = self.product_category_entry.get()
            price = float(self.product_price_entry.get())
            quantity = int(self.product_quantity_entry.get())
            min_stock = int(self.product_min_stock_entry.get())
            supplier = self.product_supplier_entry.get()
            
            if not name:
                messagebox.showerror("Error", "Product name is required")
                return
            
            self.product_manager.update_product(product_id, name, description, category, price, quantity, min_stock, supplier)
            messagebox.showinfo("Success", "Product updated successfully!")
            self.clear_product_fields()
            self.refresh_products_list()
            self.refresh_transaction_products()
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numeric values for price, quantity, and min stock")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    def delete_product(self):
        selected = self.products_tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a product to delete")
            return
        
        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this product?"):
            try:
                product_id = self.products_tree.item(selected[0])['values'][0]
                self.product_manager.delete_product(product_id)
                messagebox.showinfo("Success", "Product deleted successfully!")
                self.clear_product_fields()
                self.refresh_products_list()
                self.refresh_transaction_products()
            except Exception as e:
                messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    def clear_product_fields(self):
        self.product_name_entry.delete(0, tk.END)
        self.product_desc_entry.delete(0, tk.END)
        self.product_category_entry.delete(0, tk.END)
        self.product_price_entry.delete(0, tk.END)
        self.product_quantity_entry.delete(0, tk.END)
        self.product_min_stock_entry.delete(0, tk.END)
        self.product_supplier_entry.delete(0, tk.END)
    
    def on_product_select(self, event):
        selected = self.products_tree.selection()
        if selected:
            item = self.products_tree.item(selected[0])
            values = item['values']
            
            # Clear and populate fields
            self.clear_product_fields()
            self.product_name_entry.insert(0, values[1])
            self.product_desc_entry.insert(0, values[2] if values[2] else '')
            self.product_category_entry.insert(0, values[3] if values[3] else '')
            self.product_price_entry.insert(0, values[4])
            self.product_quantity_entry.insert(0, values[5])
            self.product_min_stock_entry.insert(0, values[6])
            self.product_supplier_entry.insert(0, values[7] if values[7] else '')
    
    def refresh_products_list(self):
        # Clear existing items
        for item in self.products_tree.get_children():
            self.products_tree.delete(item)
        
        # Add products
        products = self.product_manager.get_all_products()
        for product in products:
            # Format the display values
            display_values = (
                product[0],  # ID
                product[1],  # Name
                product[3] if product[3] else '',  # Category
                f"${product[4]:.2f}",  # Price
                product[5],  # Quantity
                product[6],  # Min stock
                product[7] if product[7] else ''  # Supplier
            )
            self.products_tree.insert('', 'end', values=display_values)
    
    # Transaction management methods
    def add_transaction(self):
        try:
            product_selection = self.transaction_product_combo.get()
            transaction_type = self.transaction_type_combo.get()
            quantity = int(self.transaction_quantity_entry.get())
            price = float(self.transaction_price_entry.get())
            notes = self.transaction_notes_entry.get()
            
            if not product_selection or not transaction_type:
                messagebox.showerror("Error", "Please select product and transaction type")
                return
            
            # Extract product ID from selection
            product_id = int(product_selection.split(' - ')[0])
            
            # Check stock for OUT transactions
            if transaction_type == 'OUT':
                products = self.product_manager.get_all_products()
                current_stock = None
                for product in products:
                    if product[0] == product_id:
                        current_stock = product[5]
                        break
                
                if current_stock is not None and quantity > current_stock:
                    messagebox.showerror("Error", f"Insufficient stock! Available: {current_stock}")
                    return
            
            # Add transaction
            self.transaction_manager.add_transaction(
                product_id, transaction_type, quantity, price, 
                self.auth_system.current_user['id'], notes
            )
            
            # Update stock
            self.product_manager.update_stock(product_id, quantity, transaction_type)
            
            messagebox.showinfo("Success", "Transaction added successfully!")
            self.clear_transaction_fields()
            self.refresh_transactions_list()
            self.refresh_products_list()
            self.refresh_stock_alerts()
            
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numeric values for quantity and price")
        except Exception as e:
            messagebox.showerror("Error", f"An error occurred: {str(e)}")
    
    def clear_transaction_fields(self):
        self.transaction_product_combo.set('')
        self.transaction_type_combo.set('')
        self.transaction_quantity_entry.delete(0, tk.END)
        self.transaction_price_entry.delete(0, tk.END)
        self.transaction_notes_entry.delete(0, tk.END)
    
    def refresh_transaction_products(self):
        products = self.product_manager.get_all_products()
        product_list = [f"{product[0]} - {product[1]}" for product in products]
        self.transaction_product_combo['values'] = product_list
    
    def refresh_transactions_list(self):
        # Clear existing items
        for item in self.transactions_tree.get_children():
            self.transactions_tree.delete(item)
        
        # Add transactions
        transactions = self.transaction_manager.get_all_transactions()
        for transaction in transactions:
            display_values = (
                transaction[0],  # ID
                transaction[1],  # Product name
                transaction[2],  # Type
                transaction[3],  # Quantity
                f"${transaction[4]:.2f}",  # Price
                f"${transaction[5]:.2f}",  # Total
                transaction[6],  # User
                transaction[8][:16] if len(transaction[8]) > 16 else transaction[8]  # Date (truncated)
            )
            self.transactions_tree.insert('', 'end', values=display_values)
    
    # Report methods
    def generate_inventory_pdf(self):
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".pdf",
                filetypes=[("PDF files", "*.pdf")],
                title="Save Inventory Report"
            )
            if filename:
                self.report_generator.generate_inventory_report(filename)
                messagebox.showinfo("Success", f"Inventory report saved as {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate report: {str(e)}")
    
    def export_inventory_csv(self):
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")],
                title="Export Inventory to CSV"
            )
            if filename:
                products = self.product_manager.get_all_products()
                headers = ['ID', 'Name', 'Description', 'Category', 'Price', 'Quantity', 'Min Stock', 'Supplier', 'Created', 'Updated']
                self.report_generator.export_to_csv(products, filename, headers)
                messagebox.showinfo("Success", f"Inventory exported as {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export data: {str(e)}")
    
    def generate_transaction_pdf(self):
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".pdf",
                filetypes=[("PDF files", "*.pdf")],
                title="Save Transaction Report"
            )
            if filename:
                start_date = self.start_date_entry.get()
                end_date = self.end_date_entry.get()
                
                # Validate dates
                try:
                    datetime.strptime(start_date, '%Y-%m-%d')
                    datetime.strptime(end_date, '%Y-%m-%d')
                except ValueError:
                    messagebox.showerror("Error", "Please enter dates in YYYY-MM-DD format")
                    return
                
                self.report_generator.generate_transaction_report(filename, start_date, end_date)
                messagebox.showinfo("Success", f"Transaction report saved as {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate report: {str(e)}")
    
    def export_transaction_csv(self):
        try:
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")],
                title="Export Transactions to CSV"
            )
            if filename:
                start_date = self.start_date_entry.get()
                end_date = self.end_date_entry.get()
                
                # Validate dates
                try:
                    datetime.strptime(start_date, '%Y-%m-%d')
                    datetime.strptime(end_date, '%Y-%m-%d')
                except ValueError:
                    messagebox.showerror("Error", "Please enter dates in YYYY-MM-DD format")
                    return
                
                transactions = self.transaction_manager.get_transactions_by_date_range(start_date, end_date)
                headers = ['ID', 'Product', 'Type', 'Quantity', 'Price', 'Total', 'User', 'Notes', 'Date']
                self.report_generator.export_to_csv(transactions, filename, headers)
                messagebox.showinfo("Success", f"Transactions exported as {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export data: {str(e)}")
    
    def refresh_statistics(self):
        try:
            conn = self.db_manager.get_connection()
            cursor = conn.cursor()
            
            stats = []
            
            # Total products
            cursor.execute("SELECT COUNT(*) FROM products")
            total_products = cursor.fetchone()[0]
            stats.append(f"Total Products: {total_products}")
            
            # Total inventory value
            cursor.execute("SELECT SUM(price * quantity) FROM products")
            total_value = cursor.fetchone()[0]
            stats.append(f"Total Inventory Value: ${total_value:.2f}" if total_value else "Total Inventory Value: $0.00")
            
            # Low stock items
            cursor.execute("SELECT COUNT(*) FROM products WHERE quantity <= min_stock_level")
            low_stock_count = cursor.fetchone()[0]
            stats.append(f"Low Stock Items: {low_stock_count}")
            
            # Total transactions today
            cursor.execute("SELECT COUNT(*) FROM transactions WHERE DATE(created_at) = DATE('now')")
            today_transactions = cursor.fetchone()[0]
            stats.append(f"Transactions Today: {today_transactions}")
            
            # Top 5 products by quantity
            cursor.execute("SELECT name, quantity FROM products ORDER BY quantity DESC LIMIT 5")
            top_products = cursor.fetchall()
            stats.append("\nTop 5 Products by Stock:")
            for i, (name, qty) in enumerate(top_products, 1):
                stats.append(f"  {i}. {name}: {qty} units")
            
            # Recent transactions
            cursor.execute("""
                SELECT p.name, t.transaction_type, t.quantity, t.created_at
                FROM transactions t
                JOIN products p ON t.product_id = p.id
                ORDER BY t.created_at DESC
                LIMIT 5
            """)
            recent_transactions = cursor.fetchall()
            stats.append("\nRecent Transactions:")
            for name, t_type, qty, date in recent_transactions:
                stats.append(f"  {name}: {t_type} {qty} units ({date[:16]})")
            
            conn.close()
            
            # Display statistics
            self.stats_text.delete(1.0, tk.END)
            self.stats_text.insert(1.0, '\n'.join(stats))
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to refresh statistics: {str(e)}")
    
    def refresh_stock_alerts(self):
        # Clear existing items
        for item in self.alerts_tree.get_children():
            self.alerts_tree.delete(item)
        
        # Add low stock alerts
        low_stock_products = self.product_manager.get_low_stock_products()
        for product in low_stock_products:
            status = "CRITICAL" if product[5] == 0 else "LOW STOCK"
            display_values = (
                product[1],  # Name
                product[5],  # Current stock
                product[6],  # Min stock level
                status
            )
            self.alerts_tree.insert('', 'end', values=display_values)
    
    def logout(self):
        self.auth_system.logout()
        self.show_login_screen()
    
    def run(self):
        self.root.mainloop()

# Main execution
if __name__ == "__main__":
    try:
        # Check if reportlab is installed
        import reportlab
        app = InventoryGUI()
        app.run()
    except ImportError:
        print("This application requires the 'reportlab' library for PDF generation.")
        print("Please install it using: pip install reportlab")
        print("Running without PDF functionality...")
        
        # Create a version without reportlab dependency
        class SimpleInventoryGUI(InventoryGUI):
            def generate_inventory_pdf(self):
                messagebox.showerror("Error", "PDF generation requires reportlab library.\nPlease install with: pip install reportlab")
            
            def generate_transaction_pdf(self):
                messagebox.showerror("Error", "PDF generation requires reportlab library.\nPlease install with: pip install reportlab")
        
        app = SimpleInventoryGUI()
        app.run()