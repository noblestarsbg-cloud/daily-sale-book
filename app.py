import os
import json
from datetime import datetime, date, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import extract, or_, and_
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import io

app = Flask(__name__)
app.config["SECRET_KEY"] = "daily-sale-book-secret-key-12345"
basedir = os.path.abspath(os.path.dirname(__file__))
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(basedir, "data", "salesbook.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

# Ensure data directory exists
os.makedirs("data", exist_ok=True)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    full_name = db.Column(db.String(100))
    role = db.Column(db.String(20), default="staff") # staff, supervisor
    department = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256')

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_supervisor(self):
        return self.role == "supervisor"

class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    sku = db.Column(db.String(50), unique=True)
    category = db.Column(db.String(50))
    unit_price = db.Column(db.Float, default=0.0)
    unit = db.Column(db.String(20), default="pcs")
    is_active = db.Column(db.Boolean, default=True)

class SaleRecord(db.Model):
    __tablename__ = "sale_records"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    sale_date = db.Column(db.Date, nullable=False, default=date.today)
    customer_name = db.Column(db.String(100))
    customer_phone = db.Column(db.String(20))
    
    # Consolidated Item Fields
    item_name = db.Column(db.String(200))
    quantity = db.Column(db.Float, default=1.0)
    unit_price = db.Column(db.Float, default=0.0)
    origin_price = db.Column(db.Float, default=0.0) # Product Cost
    supplied_source = db.Column(db.String(100))
    
    notes = db.Column(db.Text)
    discount = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default="pending") # pending, approved, rejected
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id], backref="sales")
    approver = db.relationship("User", foreign_keys=[approved_by])

    @property
    def amount(self):
        return self.quantity * self.unit_price

    @property
    def ordinary_amount(self):
        return self.quantity * self.origin_price

    @property
    def balance(self):
        # Product Profit
        return self.amount - self.ordinary_amount - self.discount

    @property
    def total(self):
        return self.amount - self.discount

class Expense(db.Model):
    __tablename__ = "expenses"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    expense_date = db.Column(db.Date, nullable=False, default=date.today)
    category = db.Column(db.String(50))
    description = db.Column(db.String(200))
    amount = db.Column(db.Float, default=0.0)
    payment_method = db.Column(db.String(50), default="Cash")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", backref="expenses")

class CashTransaction(db.Model):
    __tablename__ = "cash_transactions"
    id = db.Column(db.Integer, primary_key=True)
    trans_date = db.Column(db.Date, nullable=False, default=date.today)
    type = db.Column(db.String(20)) # Income, Expense
    category = db.Column(db.String(50))
    description = db.Column(db.String(200))
    amount = db.Column(db.Float, default=0.0)
    reference_id = db.Column(db.String(50)) # e.g., SALE-1, EXP-5
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class WorkReport(db.Model):
    __tablename__ = "work_reports"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    report_date = db.Column(db.Date, nullable=False, default=date.today)
    tasks_done = db.Column(db.Text)
    challenges = db.Column(db.Text)
    plan_tomorrow = db.Column(db.Text)
    hours_worked = db.Column(db.Float, default=8.0)
    status = db.Column(db.String(20), default="submitted") # submitted, reviewed
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reviewed_at = db.Column(db.DateTime)
    review_note = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", foreign_keys=[user_id], backref="work_reports")
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])

# ---------------------------------------------------------------------------
# Auth & Helpers
# ---------------------------------------------------------------------------

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def supervisor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_supervisor:
            flash("Supervisor permission required.", "danger")
            return redirect(url_for("dashboard"))
        return f(*args, **kwargs)
    return decorated_function

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            if not user.is_active:
                flash("Account is deactivated.", "danger")
                return redirect(url_for("login"))
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username  = request.form.get("username", "").strip()
        email     = request.form.get("email", "").strip().lower()
        full_name = request.form.get("full_name", "").strip()
        password  = request.form.get("password", "")
        department= request.form.get("department", "").strip()

        if email != "noblestarsbg@gmail.com":
            flash("Registration is restricted. Please contact noblestarsbg@gmail.com for access.", "danger")
            return redirect(url_for("register"))

        if User.query.filter_by(username=username).first():
            flash("Username already taken.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("Email already registered.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        else:
            user = User(username=username, email=email, full_name=full_name,
                        role="supervisor", department=department)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash("Admin account created! Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/dashboard")
@login_required
def dashboard():
    today = date.today()
    
    # Sales summary for today
    q_sales = SaleRecord.query.filter_by(sale_date=today)
    if not current_user.is_supervisor:
        q_sales = q_sales.filter_by(user_id=current_user.id)
    
    today_sales = q_sales.all()
    today_revenue = sum(s.total for s in today_sales)
    today_profit = sum(s.balance for s in today_sales if s.status == "approved")
    
    # Pending approvals
    pending_count = 0
    if current_user.is_supervisor:
        pending_count = SaleRecord.query.filter_by(status="pending").count()
    
    # Recent activities
    recent_sales = q_sales.order_by(SaleRecord.created_at.desc()).limit(5).all()
    
    return render_template("dashboard.html", 
                           today_revenue=today_revenue,
                           today_profit=today_profit,
                           pending_count=pending_count,
                           recent_sales=recent_sales)

# ---------------------------------------------------------------------------
# Sales Records
# ---------------------------------------------------------------------------

@app.route("/sales")
@login_required
def sales_list():
    page = request.args.get("page", 1, type=int)
    date_from = request.args.get("date_from", "")
    date_to   = request.args.get("date_to", "")
    status    = request.args.get("status", "")

    q = SaleRecord.query
    if not current_user.is_supervisor:
        q = q.filter_by(user_id=current_user.id)
    if date_from:
        q = q.filter(SaleRecord.sale_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        q = q.filter(SaleRecord.sale_date <= datetime.strptime(date_to, "%Y-%m-%d").date())
    if status:
        q = q.filter_by(status=status)

    sales = q.order_by(SaleRecord.sale_date.desc(), SaleRecord.created_at.desc()).paginate(page=page, per_page=20)
    return render_template("sales_list.html", sales=sales,
                           date_from=date_from, date_to=date_to, status=status)

@app.route("/sales/new", methods=["GET", "POST"])
@login_required
def sale_new():
    products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
    if request.method == "POST":
        sale_date     = request.form.get("sale_date") or str(date.today())
        customer_name = request.form.get("customer_name", "").strip()
        item_name     = request.form.get("item_name", "").strip()
        supplied_source = request.form.get("supplied_source", "").strip()
        quantity      = float(request.form.get("quantity", 1) or 1)
        unit_price    = float(request.form.get("unit_price", 0) or 0)
        origin_price  = float(request.form.get("origin_price", 0) or 0)
        notes         = request.form.get("notes", "").strip()
        discount      = float(request.form.get("discount", 0) or 0)

        sale = SaleRecord(
            user_id=current_user.id,
            sale_date=datetime.strptime(sale_date, "%Y-%m-%d").date(),
            customer_name=customer_name,
            item_name=item_name,
            supplied_source=supplied_source,
            quantity=quantity,
            unit_price=unit_price,
            origin_price=origin_price,
            notes=notes,
            discount=discount,
            status="pending"
        )
        db.session.add(sale)
        db.session.commit()
        flash("Sale record saved successfully!", "success")
        return redirect(url_for("sales_list"))

    return render_template("sale_form.html", products=products, today=str(date.today()))

@app.route("/sales/<int:sale_id>")
@login_required
def sale_detail(sale_id):
    sale = SaleRecord.query.get_or_404(sale_id)
    if not current_user.is_supervisor and sale.user_id != current_user.id:
        abort(403)
    return render_template("sale_detail.html", sale=sale)

@app.route("/sales/<int:sale_id>/edit", methods=["GET", "POST"])
@login_required
def sale_edit(sale_id):
    sale = SaleRecord.query.get_or_404(sale_id)
    if not current_user.is_supervisor and sale.user_id != current_user.id:
        abort(403)
    if sale.status == "approved" and not current_user.is_supervisor:
        flash("Approved sales cannot be edited.", "warning")
        return redirect(url_for("sale_detail", sale_id=sale_id))

    products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
    if request.method == "POST":
        sale.sale_date     = datetime.strptime(request.form.get("sale_date"), "%Y-%m-%d").date()
        sale.customer_name = request.form.get("customer_name", "").strip()
        sale.item_name     = request.form.get("item_name", "").strip()
        sale.supplied_source = request.form.get("supplied_source", "").strip()
        sale.quantity      = float(request.form.get("quantity", 1) or 1)
        sale.unit_price    = float(request.form.get("unit_price", 0) or 0)
        sale.origin_price  = float(request.form.get("origin_price", 0) or 0)
        sale.notes         = request.form.get("notes", "").strip()
        sale.discount      = float(request.form.get("discount", 0) or 0)
        
        if not current_user.is_supervisor:
            sale.status = "pending"

        db.session.commit()
        flash("Sale record updated successfully!", "success")
        return redirect(url_for("sale_detail", sale_id=sale_id))

    return render_template("sale_form.html", sale=sale, products=products, today=str(date.today()))

@app.route("/sales/<int:sale_id>/delete", methods=["POST"])
@login_required
def sale_delete(sale_id):
    sale = SaleRecord.query.get_or_404(sale_id)
    if not current_user.is_supervisor and sale.user_id != current_user.id:
        abort(403)
    
    # Remove from Cash Book if it was approved
    CashTransaction.query.filter_by(reference_id=f"SALE-{sale.id}").delete()
    
    db.session.delete(sale)
    db.session.commit()
    flash("Sale record deleted.", "info")
    return redirect(url_for("sales_list"))

@app.route("/sales/<int:sale_id>/approve", methods=["POST"])
@login_required
@supervisor_required
def sale_approve(sale_id):
    sale = SaleRecord.query.get_or_404(sale_id)
    action = request.form.get("action")
    if action == "approve":
        sale.status      = "approved"
        sale.approved_by = current_user.id
        sale.approved_at = datetime.utcnow()
        
        # Link to Cash Book as Revenue
        ct = CashTransaction(
            trans_date=sale.sale_date,
            type="Income",
            category="Sales",
            description=f"Sale #{sale.id} - {sale.item_name} ({sale.customer_name})",
            amount=sale.total,
            reference_id=f"SALE-{sale.id}"
        )
        db.session.add(ct)
        flash("Sale approved and linked to Cash Book.", "success")
    elif action == "reject":
        sale.status = "rejected"
        flash("Sale rejected.", "warning")
    db.session.commit()
    return redirect(url_for("approvals"))

# ---------------------------------------------------------------------------
# Expenses
# ---------------------------------------------------------------------------

@app.route("/expenses")
@login_required
def expenses_list():
    page = request.args.get("page", 1, type=int)
    date_from = request.args.get("date_from", "")
    date_to   = request.args.get("date_to", "")
    category  = request.args.get("category", "")

    q = Expense.query
    if not current_user.is_supervisor:
        q = q.filter_by(user_id=current_user.id)
    if date_from:
        q = q.filter(Expense.expense_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        q = q.filter(Expense.expense_date <= datetime.strptime(date_to, "%Y-%m-%d").date())
    if category:
        q = q.filter_by(category=category)

    expenses = q.order_by(Expense.expense_date.desc()).paginate(page=page, per_page=20)
    return render_template("expenses_list.html", expenses=expenses,
                           date_from=date_from, date_to=date_to, category=category)

@app.route("/expenses/new", methods=["GET", "POST"])
@login_required
def expense_new():
    if request.method == "POST":
        exp_date = datetime.strptime(request.form.get("expense_date"), "%Y-%m-%d").date()
        amount = float(request.form.get("amount", 0) or 0)
        desc = request.form.get("description", "").strip()
        cat = request.form.get("category", "General").strip()
        
        exp = Expense(
            user_id=current_user.id,
            expense_date=exp_date,
            category=cat,
            description=desc,
            amount=amount,
            payment_method=request.form.get("payment_method", "Cash").strip()
        )
        db.session.add(exp)
        db.session.flush()
        
        # Link to Cash Book as Expense
        ct = CashTransaction(
            trans_date=exp_date,
            type="Expense",
            category=cat,
            description=f"Expense: {desc}",
            amount=amount,
            reference_id=f"EXP-{exp.id}"
        )
        db.session.add(ct)
        
        db.session.commit()
        flash("Expense recorded and linked to Cash Book!", "success")
        return redirect(url_for("expenses_list"))
    return render_template("expense_form.html", today=str(date.today()))

@app.route("/expenses/<int:exp_id>/delete", methods=["POST"])
@login_required
def expense_delete(exp_id):
    exp = Expense.query.get_or_404(exp_id)
    if not current_user.is_supervisor and exp.user_id != current_user.id:
        abort(403)
    
    # Remove from Cash Book
    CashTransaction.query.filter_by(reference_id=f"EXP-{exp.id}").delete()
    
    db.session.delete(exp)
    db.session.commit()
    flash("Expense deleted.", "info")
    return redirect(url_for("expenses_list"))

# ---------------------------------------------------------------------------
# Cash Book
# ---------------------------------------------------------------------------

@app.route("/cash-book")
@login_required
def cash_book():
    page = request.args.get("page", 1, type=int)
    date_from = request.args.get("date_from", "")
    date_to   = request.args.get("date_to", "")
    trans_type = request.args.get("type", "")

    q = CashTransaction.query
    if date_from:
        q = q.filter(CashTransaction.trans_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        q = q.filter(CashTransaction.trans_date <= datetime.strptime(date_to, "%Y-%m-%d").date())
    if trans_type:
        q = q.filter_by(type=trans_type)

    transactions = q.order_by(CashTransaction.trans_date.desc(), CashTransaction.created_at.desc()).paginate(page=page, per_page=30)
    
    # Calculate totals
    income = db.session.query(db.func.sum(CashTransaction.amount)).filter_by(type="Income")
    expense = db.session.query(db.func.sum(CashTransaction.amount)).filter_by(type="Expense")
    
    if date_from:
        income = income.filter(CashTransaction.trans_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
        expense = expense.filter(CashTransaction.trans_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        income = income.filter(CashTransaction.trans_date <= datetime.strptime(date_to, "%Y-%m-%d").date())
        expense = expense.filter(CashTransaction.trans_date <= datetime.strptime(date_to, "%Y-%m-%d").date())
        
    total_income = income.scalar() or 0.0
    total_expense = expense.scalar() or 0.0
    net_balance = total_income - total_expense

    return render_template("cash_book.html", 
                           transactions=transactions,
                           total_income=total_income,
                           total_expense=total_expense,
                           net_balance=net_balance,
                           date_from=date_from, date_to=date_to, trans_type=trans_type)

# ---------------------------------------------------------------------------
# Remaining Routes (Work Reports, Analytics, etc.)
# ---------------------------------------------------------------------------

@app.route("/approvals")
@login_required
@supervisor_required
def approvals():
    pending = SaleRecord.query.filter_by(status="pending")\
        .order_by(SaleRecord.sale_date.desc()).all()
    return render_template("approvals.html", pending=pending)

@app.route("/work-reports")
@login_required
def work_reports():
    page = request.args.get("page", 1, type=int)
    date_from = request.args.get("date_from", "")
    date_to   = request.args.get("date_to", "")

    q = WorkReport.query
    if not current_user.is_supervisor:
        q = q.filter_by(user_id=current_user.id)
    if date_from:
        q = q.filter(WorkReport.report_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        q = q.filter(WorkReport.report_date <= datetime.strptime(date_to, "%Y-%m-%d").date())

    reports = q.order_by(WorkReport.report_date.desc()).paginate(page=page, per_page=20)
    return render_template("work_reports.html", reports=reports,
                           date_from=date_from, date_to=date_to)

@app.route("/work-reports/new", methods=["GET", "POST"])
@login_required
def work_report_new():
    today = date.today()
    existing = WorkReport.query.filter_by(user_id=current_user.id, report_date=today).first()
    if existing:
        return redirect(url_for("work_report_edit", report_id=existing.id))

    if request.method == "POST":
        report = WorkReport(
            user_id=current_user.id,
            report_date=datetime.strptime(request.form.get("report_date", str(today)), "%Y-%m-%d").date(),
            tasks_done=request.form.get("tasks_done", "").strip(),
            challenges=request.form.get("challenges", "").strip(),
            plan_tomorrow=request.form.get("plan_tomorrow", "").strip(),
            hours_worked=float(request.form.get("hours_worked", 8) or 8),
            status="submitted"
        )
        db.session.add(report)
        db.session.commit()
        flash("Work report submitted!", "success")
        return redirect(url_for("work_reports"))

    return render_template("work_report_form.html", today=str(today))

@app.route("/work-reports/<int:report_id>/edit", methods=["GET", "POST"])
@login_required
def work_report_edit(report_id):
    report = WorkReport.query.get_or_404(report_id)
    if not current_user.is_supervisor and report.user_id != current_user.id:
        abort(403)

    if request.method == "POST":
        report.tasks_done    = request.form.get("tasks_done", "").strip()
        report.challenges    = request.form.get("challenges", "").strip()
        report.plan_tomorrow = request.form.get("plan_tomorrow", "").strip()
        report.hours_worked  = float(request.form.get("hours_worked", 8) or 8)
        db.session.commit()
        flash("Work report updated!", "success")
        return redirect(url_for("work_reports"))

    return render_template("work_report_form.html", report=report, today=str(date.today()))

@app.route("/analytics")
@login_required
def analytics():
    # Simple analytics for now
    today = date.today()
    start_of_month = today.replace(day=1)
    
    sales = SaleRecord.query.filter(SaleRecord.sale_date >= start_of_month).all()
    expenses = Expense.query.filter(Expense.expense_date >= start_of_month).all()
    
    total_sales = sum(s.total for s in sales)
    total_expenses = sum(e.amount for e in expenses)
    total_profit = sum(s.balance for s in sales if s.status == "approved")
    
    return render_template("analytics.html", 
                           total_sales=total_sales, 
                           total_expenses=total_expenses,
                           total_profit=total_profit)

@app.route("/monthly-report")
@login_required
@supervisor_required
def monthly_report():
    today = date.today()
    year  = request.args.get("year",  today.year,  type=int)
    month = request.args.get("month", today.month, type=int)
    
    records = SaleRecord.query.filter(
        extract("year", SaleRecord.sale_date) == year,
        extract("month", SaleRecord.sale_date) == month
    ).all()
    
    total_revenue = sum(s.total for s in records)
    total_profit = sum(s.balance for s in records if s.status == "approved")
    
    months = [{"value": i, "name": date(2000, i, 1).strftime("%B")} for i in range(1, 13)]
    years  = list(range(today.year - 3, today.year + 2))
    
    return render_template("monthly_report.html",
                           year=year, month=month, months=months, years=years,
                           total_revenue=total_revenue, total_profit=total_profit,
                           month_name=date(year, month, 1).strftime("%B %Y"))

@app.route("/import", methods=["GET", "POST"])
@login_required
@supervisor_required
def import_data():
    if request.method == "POST":
        import_type = request.form.get("import_type")
        file = request.files.get("file")
        
        if not file or not file.filename.endswith(('.xlsx', '.xls')):
            flash("Please upload a valid Excel file.", "danger")
            return redirect(url_for("import_data"))
            
        try:
            wb = openpyxl.load_workbook(file, data_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(min_row=2, values_only=True))
            
            count = 0
            if import_type == "sales":
                for row in rows:
                    if not row[0]: continue
                    # Date, Customer, Item, Qty, Price, OriginPrice, Source, Discount, Notes
                    sale_date = row[0]
                    if not isinstance(sale_date, (date, datetime)):
                        try:
                            sale_date = datetime.strptime(str(sale_date).split(' ')[0], "%Y-%m-%d").date()
                        except: continue
                    
                    sale = SaleRecord(
                        user_id=current_user.id,
                        sale_date=sale_date,
                        customer_name=str(row[1]) if row[1] else "",
                        item_name=str(row[2]) if row[2] else "General Service",
                        quantity=float(row[3]) if row[3] else 1.0,
                        unit_price=float(row[4]) if row[4] else 0.0,
                        origin_price=float(row[5]) if row[5] else 0.0,
                        supplied_source=str(row[6]) if row[6] else "Server",
                        discount=float(row[7]) if row[7] else 0.0,
                        notes=str(row[8]) if row[8] else "",
                        status="approved",
                        approved_by=current_user.id,
                        approved_at=datetime.utcnow()
                    )
                    db.session.add(sale)
                    db.session.flush()
                    
                    # Link to Cash Book
                    ct = CashTransaction(
                        trans_date=sale_date,
                        type="Income",
                        category="Sales",
                        description=f"Imported Sale: {sale.item_name} ({sale.customer_name})",
                        amount=sale.total,
                        reference_id=f"SALE-{sale.id}"
                    )
                    db.session.add(ct)
                    count += 1
            
            db.session.commit()
            flash(f"Successfully imported {count} records.", "success")
            return redirect(url_for("dashboard"))
        except Exception as e:
            db.session.rollback()
            flash(f"Import failed: {str(e)}", "danger")
            
    return render_template("import.html")

@app.route("/products")
@login_required
def products():
    prods = Product.query.order_by(Product.category, Product.name).all()
    return render_template("products.html", products=prods)

@app.route("/users")
@login_required
@supervisor_required
def users_list():
    users = User.query.order_by(User.role, User.full_name).all()
    return render_template("users.html", users=users)

@app.route("/users/<int:uid>/toggle", methods=["POST"])
@login_required
@supervisor_required
def user_toggle(uid):
    user = User.query.get_or_404(uid)
    if user.id == current_user.id:
        flash("Cannot deactivate yourself.", "warning")
    else:
        user.is_active = not user.is_active
        db.session.commit()
        flash(f"User {'activated' if user.is_active else 'deactivated'}.", "info")
    return redirect(url_for("users_list"))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        # Pre-populate fixed items if empty
        if Product.query.count() == 0:
            items = [
                "airticket", "airticket/date change", "airticket/dummy",
                "hotel", "hotel/dummy", "car rental", "bus ticket",
                "visa service", "general service", "estate service"
            ]
            for item in items:
                db.session.add(Product(name=item, category="Service"))
            db.session.commit()
    app.run(host="0.0.0.0", port=5050)
