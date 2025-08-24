import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import datetime, timedelta
import json
import os

# Data Classes (same as before)
class Book:
    def __init__(self, book_id, title, author, isbn, copies=1):
        self.book_id = book_id
        self.title = title
        self.author = author
        self.isbn = isbn
        self.total_copies = copies
        self.available_copies = copies
        self.borrowed_by = []

    def to_dict(self):
        return {
            'book_id': self.book_id,
            'title': self.title,
            'author': self.author,
            'isbn': self.isbn,
            'total_copies': self.total_copies,
            'available_copies': self.available_copies,
            'borrowed_by': self.borrowed_by
        }

    @classmethod
    def from_dict(cls, data):
        book = cls(data['book_id'], data['title'], data['author'], data['isbn'], data['total_copies'])
        book.available_copies = data['available_copies']
        book.borrowed_by = data['borrowed_by']
        return book

class User:
    def __init__(self, user_id, name, email, phone):
        self.user_id = user_id
        self.name = name
        self.email = email
        self.phone = phone
        self.borrowed_books = []
        self.registration_date = datetime.now()
        self.total_late_fees = 0.0

    def to_dict(self):
        return {
            'user_id': self.user_id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'borrowed_books': self.borrowed_books,
            'registration_date': self.registration_date.isoformat(),
            'total_late_fees': self.total_late_fees
        }

    @classmethod
    def from_dict(cls, data):
        user = cls(data['user_id'], data['name'], data['email'], data['phone'])
        user.borrowed_books = data['borrowed_books']
        user.registration_date = datetime.fromisoformat(data['registration_date'])
        user.total_late_fees = data['total_late_fees']
        return user

class BorrowRecord:
    def __init__(self, user_id, book_id, borrow_date=None, due_date=None, return_date=None):
        self.user_id = user_id
        self.book_id = book_id
        self.borrow_date = borrow_date or datetime.now()
        self.due_date = due_date or (self.borrow_date + timedelta(days=14))
        self.return_date = return_date
        self.late_fee = 0.0

    def calculate_late_fee(self, fee_per_day=1.0):
        if self.return_date and self.return_date > self.due_date:
            days_late = (self.return_date - self.due_date).days
            self.late_fee = days_late * fee_per_day
        elif not self.return_date and datetime.now() > self.due_date:
            days_late = (datetime.now() - self.due_date).days
            self.late_fee = days_late * fee_per_day
        return self.late_fee

    def to_dict(self):
        return {
            'user_id': self.user_id,
            'book_id': self.book_id,
            'borrow_date': self.borrow_date.isoformat(),
            'due_date': self.due_date.isoformat(),
            'return_date': self.return_date.isoformat() if self.return_date else None,
            'late_fee': self.late_fee
        }

    @classmethod
    def from_dict(cls, data):
        record = cls(
            data['user_id'],
            data['book_id'],
            datetime.fromisoformat(data['borrow_date']),
            datetime.fromisoformat(data['due_date']),
            datetime.fromisoformat(data['return_date']) if data['return_date'] else None
        )
        record.late_fee = data['late_fee']
        return record

class LibraryManagementSystem:
    def __init__(self, data_file="library_data.json"):
        self.books = {}
        self.users = {}
        self.borrow_records = []
        self.data_file = data_file
        self.load_data()

    def save_data(self):
        data = {
            'books': {k: v.to_dict() for k, v in self.books.items()},
            'users': {k: v.to_dict() for k, v in self.users.items()},
            'borrow_records': [record.to_dict() for record in self.borrow_records]
        }
        with open(self.data_file, 'w') as f:
            json.dump(data, f, indent=2)

    def load_data(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r') as f:
                    data = json.load(f)
                
                self.books = {k: Book.from_dict(v) for k, v in data.get('books', {}).items()}
                self.users = {k: User.from_dict(v) for k, v in data.get('users', {}).items()}
                self.borrow_records = [BorrowRecord.from_dict(record) for record in data.get('borrow_records', [])]
            except Exception as e:
                print(f"Error loading data: {e}")

    # All the same methods as before
    def add_book(self, title, author, isbn, copies=1):
        book_id = len(self.books) + 1
        while str(book_id) in self.books:
            book_id += 1
        
        book = Book(str(book_id), title, author, isbn, copies)
        self.books[str(book_id)] = book
        self.save_data()
        return book_id

    def remove_book(self, book_id):
        if book_id not in self.books:
            return False, "Book not found"
        
        active_borrows = [r for r in self.borrow_records 
                         if r.book_id == book_id and r.return_date is None]
        if active_borrows:
            return False, "Cannot remove book that is currently borrowed"
        
        del self.books[book_id]
        self.save_data()
        return True, "Book removed successfully"

    def search_books(self, query):
        results = []
        query = query.lower()
        for book in self.books.values():
            if (query in book.title.lower() or 
                query in book.author.lower() or 
                query in book.isbn.lower()):
                results.append(book)
        return results

    def register_user(self, name, email, phone):
        user_id = len(self.users) + 1
        while str(user_id) in self.users:
            user_id += 1
        
        user = User(str(user_id), name, email, phone)
        self.users[str(user_id)] = user
        self.save_data()
        return user_id

    def deregister_user(self, user_id):
        if user_id not in self.users:
            return False, "User not found"
        
        active_borrows = [r for r in self.borrow_records 
                         if r.user_id == user_id and r.return_date is None]
        if active_borrows:
            return False, "Cannot deregister user with borrowed books"
        
        if self.users[user_id].total_late_fees > 0:
            return False, f"Cannot deregister user with unpaid late fees: ${self.users[user_id].total_late_fees:.2f}"
        
        del self.users[user_id]
        self.save_data()
        return True, "User deregistered successfully"

    def borrow_book(self, user_id, book_id):
        if user_id not in self.users:
            return False, "User not found"
        
        if book_id not in self.books:
            return False, "Book not found"
        
        book = self.books[book_id]
        user = self.users[user_id]
        
        if book.available_copies <= 0:
            return False, "No copies available"
        
        active_borrows = [r for r in self.borrow_records 
                         if r.user_id == user_id and r.book_id == book_id and r.return_date is None]
        if active_borrows:
            return False, "User has already borrowed this book"
        
        current_borrows = [r for r in self.borrow_records 
                          if r.user_id == user_id and r.return_date is None]
        if len(current_borrows) >= 5:
            return False, "User has reached maximum borrowing limit (5 books)"
        
        borrow_record = BorrowRecord(user_id, book_id)
        self.borrow_records.append(borrow_record)
        
        book.available_copies -= 1
        book.borrowed_by.append(user_id)
        
        user.borrowed_books.append(borrow_record.to_dict())
        
        self.save_data()
        return True, f"Book borrowed successfully. Due date: {borrow_record.due_date.strftime('%Y-%m-%d')}"

    def return_book(self, user_id, book_id):
        if user_id not in self.users:
            return False, "User not found"
        
        if book_id not in self.books:
            return False, "Book not found"
        
        borrow_record = None
        for record in self.borrow_records:
            if (record.user_id == user_id and 
                record.book_id == book_id and 
                record.return_date is None):
                borrow_record = record
                break
        
        if not borrow_record:
            return False, "No active borrow record found"
        
        borrow_record.return_date = datetime.now()
        late_fee = borrow_record.calculate_late_fee()
        
        book = self.books[book_id]
        book.available_copies += 1
        if user_id in book.borrowed_by:
            book.borrowed_by.remove(user_id)
        
        user = self.users[user_id]
        user.total_late_fees += late_fee
        
        user.borrowed_books = [b for b in user.borrowed_books if not (
            b['user_id'] == user_id and b['book_id'] == book_id and b.get('return_date') is None
        )]
        
        self.save_data()
        
        message = "Book returned successfully."
        if late_fee > 0:
            message += f" Late fee: ${late_fee:.2f}"
        
        return True, message

    def get_user_borrowed_books(self, user_id):
        if user_id not in self.users:
            return []
        
        borrowed = []
        for record in self.borrow_records:
            if record.user_id == user_id and record.return_date is None:
                book = self.books[record.book_id]
                borrowed.append({
                    'book': book,
                    'borrow_date': record.borrow_date,
                    'due_date': record.due_date,
                    'current_late_fee': record.calculate_late_fee()
                })
        return borrowed

    def get_overdue_books(self):
        overdue = []
        current_date = datetime.now()
        
        for record in self.borrow_records:
            if record.return_date is None and record.due_date < current_date:
                book = self.books[record.book_id]
                user = self.users[record.user_id]
                overdue.append({
                    'book': book,
                    'user': user,
                    'borrow_record': record,
                    'days_overdue': (current_date - record.due_date).days,
                    'late_fee': record.calculate_late_fee()
                })
        return overdue

    def pay_late_fee(self, user_id, amount):
        if user_id not in self.users:
            return False, "User not found"
        
        user = self.users[user_id]
        if amount <= 0:
            return False, "Invalid payment amount"
        
        if amount > user.total_late_fees:
            return False, f"Payment amount exceeds total late fees (${user.total_late_fees:.2f})"
        
        user.total_late_fees -= amount
        self.save_data()
        return True, f"Payment of ${amount:.2f} processed successfully. Remaining balance: ${user.total_late_fees:.2f}"

# GUI Application
class LibraryGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Library Management System")
        self.root.geometry("1200x800")
        self.root.configure(bg='#f0f0f0')
        
        # Initialize library system
        self.lms = LibraryManagementSystem()
        
        # Style configuration
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # Configure colors
        self.style.configure('Title.TLabel', font=('Arial', 16, 'bold'), background='#f0f0f0')
        self.style.configure('Header.TLabel', font=('Arial', 12, 'bold'), background='#f0f0f0')
        
        # Create main interface
        self.create_main_interface()
        
        # Start with dashboard
        self.show_dashboard()

    def create_main_interface(self):
        # Create main frame
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Title
        title_label = ttk.Label(main_frame, text="📚 Library Management System", style='Title.TLabel')
        title_label.pack(pady=(0, 20))
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill='both', expand=True)
        
        # Create tabs
        self.create_dashboard_tab()
        self.create_books_tab()
        self.create_users_tab()
        self.create_borrowing_tab()
        self.create_reports_tab()

    def create_dashboard_tab(self):
        # Dashboard tab
        self.dashboard_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.dashboard_frame, text="📊 Dashboard")
        
        # Dashboard content will be populated by show_dashboard method
        
    def create_books_tab(self):
        # Books tab
        books_frame = ttk.Frame(self.notebook)
        self.notebook.add(books_frame, text="📚 Books")
        
        # Books management frame
        book_mgmt_frame = ttk.LabelFrame(books_frame, text="Book Management", padding="10")
        book_mgmt_frame.pack(fill='x', padx=10, pady=5)
        
        # Add book section
        add_book_frame = ttk.Frame(book_mgmt_frame)
        add_book_frame.pack(fill='x', pady=5)
        
        ttk.Label(add_book_frame, text="Add New Book", style='Header.TLabel').pack()
        
        # Input fields frame
        input_frame = ttk.Frame(add_book_frame)
        input_frame.pack(fill='x', pady=5)
        
        # Title
        ttk.Label(input_frame, text="Title:").grid(row=0, column=0, sticky='w', padx=5)
        self.book_title_entry = ttk.Entry(input_frame, width=30)
        self.book_title_entry.grid(row=0, column=1, padx=5)
        
        # Author
        ttk.Label(input_frame, text="Author:").grid(row=0, column=2, sticky='w', padx=5)
        self.book_author_entry = ttk.Entry(input_frame, width=30)
        self.book_author_entry.grid(row=0, column=3, padx=5)
        
        # ISBN
        ttk.Label(input_frame, text="ISBN:").grid(row=1, column=0, sticky='w', padx=5, pady=5)
        self.book_isbn_entry = ttk.Entry(input_frame, width=30)
        self.book_isbn_entry.grid(row=1, column=1, padx=5, pady=5)
        
        # Copies
        ttk.Label(input_frame, text="Copies:").grid(row=1, column=2, sticky='w', padx=5, pady=5)
        self.book_copies_entry = ttk.Entry(input_frame, width=10)
        self.book_copies_entry.grid(row=1, column=3, padx=5, pady=5, sticky='w')
        self.book_copies_entry.insert(0, "1")
        
        # Add button
        ttk.Button(input_frame, text="Add Book", command=self.add_book).grid(row=2, column=1, pady=10)
        
        # Search section
        search_frame = ttk.Frame(book_mgmt_frame)
        search_frame.pack(fill='x', pady=10)
        
        ttk.Label(search_frame, text="Search Books:").pack(side='left')
        self.book_search_entry = ttk.Entry(search_frame, width=30)
        self.book_search_entry.pack(side='left', padx=5)
        ttk.Button(search_frame, text="Search", command=self.search_books).pack(side='left', padx=5)
        ttk.Button(search_frame, text="Show All", command=self.show_all_books).pack(side='left', padx=5)
        
        # Books list
        list_frame = ttk.LabelFrame(books_frame, text="Books List", padding="10")
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview for books
        columns = ('ID', 'Title', 'Author', 'ISBN', 'Available', 'Total')
        self.books_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.books_tree.heading(col, text=col)
            self.books_tree.column(col, width=120)
        
        # Scrollbar for books tree
        books_scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.books_tree.yview)
        self.books_tree.configure(yscrollcommand=books_scrollbar.set)
        
        self.books_tree.pack(side='left', fill='both', expand=True)
        books_scrollbar.pack(side='right', fill='y')
        
        # Book actions frame
        book_actions_frame = ttk.Frame(list_frame)
        book_actions_frame.pack(fill='x', pady=5)
        
        ttk.Button(book_actions_frame, text="Remove Selected", command=self.remove_book).pack(side='left', padx=5)

    def create_users_tab(self):
        # Users tab
        users_frame = ttk.Frame(self.notebook)
        self.notebook.add(users_frame, text="👥 Users")
        
        # User management frame
        user_mgmt_frame = ttk.LabelFrame(users_frame, text="User Management", padding="10")
        user_mgmt_frame.pack(fill='x', padx=10, pady=5)
        
        # Add user section
        add_user_frame = ttk.Frame(user_mgmt_frame)
        add_user_frame.pack(fill='x', pady=5)
        
        ttk.Label(add_user_frame, text="Register New User", style='Header.TLabel').pack()
        
        # Input fields frame
        input_frame = ttk.Frame(add_user_frame)
        input_frame.pack(fill='x', pady=5)
        
        # Name
        ttk.Label(input_frame, text="Name:").grid(row=0, column=0, sticky='w', padx=5)
        self.user_name_entry = ttk.Entry(input_frame, width=30)
        self.user_name_entry.grid(row=0, column=1, padx=5)
        
        # Email
        ttk.Label(input_frame, text="Email:").grid(row=0, column=2, sticky='w', padx=5)
        self.user_email_entry = ttk.Entry(input_frame, width=30)
        self.user_email_entry.grid(row=0, column=3, padx=5)
        
        # Phone
        ttk.Label(input_frame, text="Phone:").grid(row=1, column=0, sticky='w', padx=5, pady=5)
        self.user_phone_entry = ttk.Entry(input_frame, width=30)
        self.user_phone_entry.grid(row=1, column=1, padx=5, pady=5)
        
        # Add button
        ttk.Button(input_frame, text="Register User", command=self.register_user).grid(row=1, column=3, pady=5)
        
        # Users list
        list_frame = ttk.LabelFrame(users_frame, text="Users List", padding="10")
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview for users
        columns = ('ID', 'Name', 'Email', 'Phone', 'Borrowed Books', 'Late Fees')
        self.users_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)
        
        for col in columns:
            self.users_tree.heading(col, text=col)
            self.users_tree.column(col, width=120)
        
        # Scrollbar for users tree
        users_scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.users_tree.yview)
        self.users_tree.configure(yscrollcommand=users_scrollbar.set)
        
        self.users_tree.pack(side='left', fill='both', expand=True)
        users_scrollbar.pack(side='right', fill='y')
        
        # User actions frame
        user_actions_frame = ttk.Frame(list_frame)
        user_actions_frame.pack(fill='x', pady=5)
        
        ttk.Button(user_actions_frame, text="View Details", command=self.view_user_details).pack(side='left', padx=5)
        ttk.Button(user_actions_frame, text="Pay Late Fees", command=self.pay_late_fees).pack(side='left', padx=5)
        ttk.Button(user_actions_frame, text="Deregister", command=self.deregister_user).pack(side='left', padx=5)

    def create_borrowing_tab(self):
        # Borrowing tab
        borrowing_frame = ttk.Frame(self.notebook)
        self.notebook.add(borrowing_frame, text="📖 Borrowing")
        
        # Borrow/Return frame
        borrow_frame = ttk.LabelFrame(borrowing_frame, text="Borrow/Return Books", padding="10")
        borrow_frame.pack(fill='x', padx=10, pady=5)
        
        # Borrow section
        borrow_section = ttk.Frame(borrow_frame)
        borrow_section.pack(fill='x', pady=5)
        
        ttk.Label(borrow_section, text="Borrow Book", style='Header.TLabel').pack()
        
        borrow_inputs = ttk.Frame(borrow_section)
        borrow_inputs.pack(fill='x', pady=5)
        
        ttk.Label(borrow_inputs, text="User ID:").grid(row=0, column=0, sticky='w', padx=5)
        self.borrow_user_id_entry = ttk.Entry(borrow_inputs, width=15)
        self.borrow_user_id_entry.grid(row=0, column=1, padx=5)
        
        ttk.Label(borrow_inputs, text="Book ID:").grid(row=0, column=2, sticky='w', padx=5)
        self.borrow_book_id_entry = ttk.Entry(borrow_inputs, width=15)
        self.borrow_book_id_entry.grid(row=0, column=3, padx=5)
        
        ttk.Button(borrow_inputs, text="Borrow", command=self.borrow_book).grid(row=0, column=4, padx=10)
        
        # Return section
        return_section = ttk.Frame(borrow_frame)
        return_section.pack(fill='x', pady=5)
        
        ttk.Label(return_section, text="Return Book", style='Header.TLabel').pack()
        
        return_inputs = ttk.Frame(return_section)
        return_inputs.pack(fill='x', pady=5)
        
        ttk.Label(return_inputs, text="User ID:").grid(row=0, column=0, sticky='w', padx=5)
        self.return_user_id_entry = ttk.Entry(return_inputs, width=15)
        self.return_user_id_entry.grid(row=0, column=1, padx=5)
        
        ttk.Label(return_inputs, text="Book ID:").grid(row=0, column=2, sticky='w', padx=5)
        self.return_book_id_entry = ttk.Entry(return_inputs, width=15)
        self.return_book_id_entry.grid(row=0, column=3, padx=5)
        
        ttk.Button(return_inputs, text="Return", command=self.return_book).grid(row=0, column=4, padx=10)
        
        # Borrowed books list
        borrowed_frame = ttk.LabelFrame(borrowing_frame, text="Currently Borrowed Books", padding="10")
        borrowed_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        # Treeview for borrowed books
        columns = ('User ID', 'User Name', 'Book ID', 'Book Title', 'Borrow Date', 'Due Date', 'Late Fee')
        self.borrowed_tree = ttk.Treeview(borrowed_frame, columns=columns, show='headings', height=12)
        
        for col in columns:
            self.borrowed_tree.heading(col, text=col)
            self.borrowed_tree.column(col, width=100)
        
        # Scrollbar for borrowed tree
        borrowed_scrollbar = ttk.Scrollbar(borrowed_frame, orient='vertical', command=self.borrowed_tree.yview)
        self.borrowed_tree.configure(yscrollcommand=borrowed_scrollbar.set)
        
        self.borrowed_tree.pack(side='left', fill='both', expand=True)
        borrowed_scrollbar.pack(side='right', fill='y')
        
        # Refresh button
        ttk.Button(borrowed_frame, text="Refresh", command=self.refresh_borrowed_books).pack(pady=5)

    def create_reports_tab(self):
        # Reports tab
        reports_frame = ttk.Frame(self.notebook)
        self.notebook.add(reports_frame, text="📊 Reports")
        
        # Reports content will be populated by refresh methods

    def show_dashboard(self):
        # Clear previous dashboard content
        for widget in self.dashboard_frame.winfo_children():
            widget.destroy()
        
        # Create dashboard content
        dashboard_content = ttk.Frame(self.dashboard_frame)
        dashboard_content.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Statistics frame
        stats_frame = ttk.LabelFrame(dashboard_content, text="Library Statistics", padding="20")
        stats_frame.pack(fill='x', pady=10)
        
        # Calculate statistics
        total_books = len(self.lms.books)
        total_copies = sum(book.total_copies for book in self.lms.books.values())
        available_copies = sum(book.available_copies for book in self.lms.books.values())
        borrowed_copies = total_copies - available_copies
        
        total_users = len(self.lms.users)
        active_borrows = len([r for r in self.lms.borrow_records if r.return_date is None])
        overdue_books = len(self.lms.get_overdue_books())
        total_late_fees = sum(user.total_late_fees for user in self.lms.users.values())
        
        # Create statistics labels
        stats_grid = ttk.Frame(stats_frame)
        stats_grid.pack()
        
        stats = [
            ("📚 Total Books", total_books),
            ("📖 Total Copies", total_copies),
            ("✅ Available", available_copies),
            ("📝 Borrowed", borrowed_copies),
            ("👥 Total Users", total_users),
            ("🔄 Active Borrows", active_borrows),
            ("⏰ Overdue Books", overdue_books),
            ("💰 Late Fees", f"${total_late_fees:.2f}")
        ]
        
        for i, (label, value) in enumerate(stats):
            row = i // 4
            col = i % 4
            
            stat_frame = ttk.Frame(stats_grid)
            stat_frame.grid(row=row, column=col, padx=20, pady=10)
            
            ttk.Label(stat_frame, text=label, font=('Arial', 10)).pack()
            ttk.Label(stat_frame, text=str(value), font=('Arial', 14, 'bold')).pack()
        
        # Quick actions frame
        actions_frame = ttk.LabelFrame(dashboard_content, text="Quick Actions", padding="20")
        actions_frame.pack(fill='x', pady=10)
        
        actions_grid = ttk.Frame(actions_frame)
        actions_grid.pack()
        
        ttk.Button(actions_grid, text="📚 Add New Book", command=lambda: self.notebook.select(1)).grid(row=0, column=0, padx=10, pady=5)
        ttk.Button(actions_grid, text="👥 Register User", command=lambda: self.notebook.select(2)).grid(row=0, column=1, padx=10, pady=5)
        ttk.Button(actions_grid, text="📖 Borrow Book", command=lambda: self.notebook.select(3)).grid(row=0, column=2, padx=10, pady=5)
        ttk.Button(actions_grid, text="📊 View Reports", command=lambda: self.notebook.select(4)).grid(row=0, column=3, padx=10, pady=5)
        
        # Recent activity frame
        recent_frame = ttk.LabelFrame(dashboard_content, text="Recent Activity", padding="20")
        recent_frame.pack(fill='both', expand=True, pady=10)
        
        # Show overdue books if any
        overdue = self.lms.get_overdue_books()
        if overdue:
            overdue_text = f"⚠️ {len(overdue)} overdue books need attention!"
            ttk.Label(recent_frame, text=overdue_text, foreground='red', font=('Arial', 12, 'bold')).pack()
            
            for item in overdue[:5]:  # Show first 5 overdue books
                overdue_info = f"• {item['book'].title} - {item['user'].name} ({item['days_overdue']} days overdue)"
                ttk.Label(recent_frame, text=overdue_info).pack(anchor='w')
        else:
            ttk.Label(recent_frame, text="✅ No overdue books!", foreground='green', font=('Arial', 12)).pack()

    # Book management methods
    def add_book(self):
        title = self.book_title_entry.get().strip()
        author = self.book_author_entry.get().strip()
        isbn = self.book_isbn_entry.get().strip()
        copies = self.book_copies_entry.get().strip()
        
        if not all([title, author, isbn]):
            messagebox.showerror("Error", "Please fill in all required fields")
            return
        
        try:
            copies = int(copies) if copies else 1
            if copies <= 0:
                raise ValueError()
        except ValueError:
            messagebox.showerror("Error", "Invalid number of copies")
            return
        
        book_id = self.lms.add_book(title, author, isbn, copies)
        messagebox.showinfo("Success", f"Book added successfully with ID: {book_id}")
        
        # Clear entries
        self.book_title_entry.delete(0, tk.END)
        self.book_author_entry.delete(0, tk.END)
        self.book_isbn_entry.delete(0, tk.END)
        self.book_copies_entry.delete(0, tk.END)
        self.book_copies_entry.insert(0, "1")
        
        self.refresh_books_list()
        self.show_dashboard()

    def remove_book(self):
        selected = self.books_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select a book to remove")
            return
        
        book_id = self.books_tree.item(selected[0])['values'][0]
        
        if messagebox.askyesno("Confirm", "Are you sure you want to remove this book?"):
            success, message = self.lms.remove_book(book_id)
            if success:
                messagebox.showinfo("Success", message)
                self.refresh_books_list()
                self.show_dashboard()
            else:
                messagebox.showerror("Error", message)

    def search_books(self):
        query = self.book_search_entry.get().strip()
        if not query:
            messagebox.showwarning("Warning", "Please enter a search query")
            return
        
        books = self.lms.search_books(query)
        self.populate_books_tree(books)

    def show_all_books(self):
        books = list(self.lms.books.values())
        self.populate_books_tree(books)

    def populate_books_tree(self, books):
        # Clear existing items
        for item in self.books_tree.get_children():
            self.books_tree.delete(item)
        
        # Add books to tree
        for book in books:
            self.books_tree.insert('', 'end', values=(
                book.book_id,
                book.title,
                book.author,
                book.isbn,
                book.available_copies,
                book.total_copies
            ))

    def refresh_books_list(self):
        self.show_all_books()

    # User management methods
    def register_user(self):
        name = self.user_name_entry.get().strip()
        email = self.user_email_entry.get().strip()
        phone = self.user_phone_entry.get().strip()
        
        if not all([name, email, phone]):
            messagebox.showerror("Error", "Please fill in all fields")
            return
        
        user_id = self.lms.register_user(name, email, phone)
        messagebox.showinfo("Success", f"User registered successfully with ID: {user_id}")
        
        # Clear entries
        self.user_name_entry.delete(0, tk.END)
        self.user_email_entry.delete(0, tk.END)
        self.user_phone_entry.delete(0, tk.END)
        
        self.refresh_users_list()
        self.show_dashboard()

    def deregister_user(self):
        selected = self.users_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select a user to deregister")
            return
        
        user_id = self.users_tree.item(selected[0])['values'][0]
        
        if messagebox.askyesno("Confirm", "Are you sure you want to deregister this user?"):
            success, message = self.lms.deregister_user(user_id)
            if success:
                messagebox.showinfo("Success", message)
                self.refresh_users_list()
                self.show_dashboard()
            else:
                messagebox.showerror("Error", message)

    def view_user_details(self):
        selected = self.users_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select a user to view details")
            return
        
        user_id = self.users_tree.item(selected[0])['values'][0]
        user = self.lms.users.get(user_id)
        
        if not user:
            messagebox.showerror("Error", "User not found")
            return
        
        # Create user details window
        details_window = tk.Toplevel(self.root)
        details_window.title(f"User Details - {user.name}")
        details_window.geometry("600x500")
        
        # User info frame
        info_frame = ttk.LabelFrame(details_window, text="User Information", padding="10")
        info_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(info_frame, text=f"ID: {user.user_id}").pack(anchor='w')
        ttk.Label(info_frame, text=f"Name: {user.name}").pack(anchor='w')
        ttk.Label(info_frame, text=f"Email: {user.email}").pack(anchor='w')
        ttk.Label(info_frame, text=f"Phone: {user.phone}").pack(anchor='w')
        ttk.Label(info_frame, text=f"Registration Date: {user.registration_date.strftime('%Y-%m-%d')}").pack(anchor='w')
        ttk.Label(info_frame, text=f"Total Late Fees: ${user.total_late_fees:.2f}").pack(anchor='w')
        
        # Borrowed books frame
        borrowed_frame = ttk.LabelFrame(details_window, text="Currently Borrowed Books", padding="10")
        borrowed_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        borrowed_books = self.lms.get_user_borrowed_books(user_id)
        
        if borrowed_books:
            # Create treeview for borrowed books
            columns = ('Book ID', 'Title', 'Author', 'Borrow Date', 'Due Date', 'Late Fee')
            borrowed_tree = ttk.Treeview(borrowed_frame, columns=columns, show='headings', height=10)
            
            for col in columns:
                borrowed_tree.heading(col, text=col)
                borrowed_tree.column(col, width=90)
            
            for item in borrowed_books:
                borrowed_tree.insert('', 'end', values=(
                    item['book'].book_id,
                    item['book'].title,
                    item['book'].author,
                    item['borrow_date'].strftime('%Y-%m-%d'),
                    item['due_date'].strftime('%Y-%m-%d'),
                    f"${item['current_late_fee']:.2f}"
                ))
            
            borrowed_tree.pack(fill='both', expand=True)
        else:
            ttk.Label(borrowed_frame, text="No books currently borrowed").pack()

    def pay_late_fees(self):
        selected = self.users_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select a user")
            return
        
        user_id = self.users_tree.item(selected[0])['values'][0]
        user = self.lms.users.get(user_id)
        
        if not user:
            messagebox.showerror("Error", "User not found")
            return
        
        if user.total_late_fees <= 0:
            messagebox.showinfo("Info", "No outstanding late fees for this user")
            return
        
        amount = simpledialog.askfloat(
            "Pay Late Fees",
            f"Current late fees: ${user.total_late_fees:.2f}\nEnter payment amount:",
            minvalue=0.01,
            maxvalue=user.total_late_fees
        )
        
        if amount:
            success, message = self.lms.pay_late_fee(user_id, amount)
            if success:
                messagebox.showinfo("Success", message)
                self.refresh_users_list()
                self.show_dashboard()
            else:
                messagebox.showerror("Error", message)

    def refresh_users_list(self):
        # Clear existing items
        for item in self.users_tree.get_children():
            self.users_tree.delete(item)
        
        # Add users to tree
        for user in self.lms.users.values():
            borrowed_count = len([r for r in self.lms.borrow_records 
                                if r.user_id == user.user_id and r.return_date is None])
            
            self.users_tree.insert('', 'end', values=(
                user.user_id,
                user.name,
                user.email,
                user.phone,
                borrowed_count,
                f"${user.total_late_fees:.2f}"
            ))

    # Borrowing methods
    def borrow_book(self):
        user_id = self.borrow_user_id_entry.get().strip()
        book_id = self.borrow_book_id_entry.get().strip()
        
        if not all([user_id, book_id]):
            messagebox.showerror("Error", "Please enter both User ID and Book ID")
            return
        
        success, message = self.lms.borrow_book(user_id, book_id)
        if success:
            messagebox.showinfo("Success", message)
            # Clear entries
            self.borrow_user_id_entry.delete(0, tk.END)
            self.borrow_book_id_entry.delete(0, tk.END)
            self.refresh_borrowed_books()
            self.refresh_books_list()
            self.refresh_users_list()
            self.show_dashboard()
        else:
            messagebox.showerror("Error", message)

    def return_book(self):
        user_id = self.return_user_id_entry.get().strip()
        book_id = self.return_book_id_entry.get().strip()
        
        if not all([user_id, book_id]):
            messagebox.showerror("Error", "Please enter both User ID and Book ID")
            return
        
        success, message = self.lms.return_book(user_id, book_id)
        if success:
            messagebox.showinfo("Success", message)
            # Clear entries
            self.return_user_id_entry.delete(0, tk.END)
            self.return_book_id_entry.delete(0, tk.END)
            self.refresh_borrowed_books()
            self.refresh_books_list()
            self.refresh_users_list()
            self.show_dashboard()
        else:
            messagebox.showerror("Error", message)

    def refresh_borrowed_books(self):
        # Clear existing items
        for item in self.borrowed_tree.get_children():
            self.borrowed_tree.delete(item)
        
        # Add borrowed books to tree
        for record in self.lms.borrow_records:
            if record.return_date is None:  # Currently borrowed
                user = self.lms.users.get(record.user_id)
                book = self.lms.books.get(record.book_id)
                
                if user and book:
                    late_fee = record.calculate_late_fee()
                    
                    self.borrowed_tree.insert('', 'end', values=(
                        user.user_id,
                        user.name,
                        book.book_id,
                        book.title,
                        record.borrow_date.strftime('%Y-%m-%d'),
                        record.due_date.strftime('%Y-%m-%d'),
                        f"${late_fee:.2f}" if late_fee > 0 else "$0.00"
                    ))

    def setup_initial_data(self):
        # Load and refresh all lists
        self.refresh_books_list()
        self.refresh_users_list()
        self.refresh_borrowed_books()

def main():
    root = tk.Tk()
    app = LibraryGUI(root)
    app.setup_initial_data()
    root.mainloop()

if __name__ == "__main__":
    main()