import os
import openpyxl
from datetime import date
from app import app, db, SaleRecord, SaleItem, Expense, CashTransaction, User

def create_test_excel(filename, import_type):
    wb = openpyxl.Workbook()
    ws = wb.active
    if import_type == "sales":
        ws.append(["Date", "Customer", "Product", "Qty", "Price", "Discount", "Notes"])
        ws.append(["2024-01-01", "Test Customer", "airticket", 1, 500, 10, "Test Sale"])
    elif import_type == "expenses":
        ws.append(["Date", "Category", "Description", "Amount", "Method"])
        ws.append(["2024-01-02", "Office", "Test Expense", 100, "Cash"])
    wb.save(filename)

def test_import(filename, import_type):
    with app.app_context():
        admin = User.query.filter_by(username="admin").first()
        wb = openpyxl.load_workbook(filename)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        
        count = 0
        if import_type == "sales":
            for row in rows:
                sale_date = date(2024, 1, 1) # Simplified for test
                sale = SaleRecord(user_id=admin.id, sale_date=sale_date, customer_name=str(row[1]), discount=float(row[5]), status="approved")
                db.session.add(sale)
                db.session.flush()
                item = SaleItem(sale_id=sale.id, product_name=str(row[2]), quantity=float(row[3]), unit_price=float(row[4]))
                db.session.add(item)
                count += 1
        elif import_type == "expenses":
            for row in rows:
                exp_date = date(2024, 1, 2) # Simplified for test
                exp = Expense(user_id=admin.id, expense_date=exp_date, category=str(row[1]), description=str(row[2]), amount=float(row[3]), payment_method=str(row[4]))
                db.session.add(exp)
                count += 1
        db.session.commit()
        print(f"Imported {count} {import_type} records successfully.")

if __name__ == "__main__":
    create_test_excel("test_sales.xlsx", "sales")
    test_import("test_sales.xlsx", "sales")
    create_test_excel("test_expenses.xlsx", "expenses")
    test_import("test_expenses.xlsx", "expenses")
    os.remove("test_sales.xlsx")
    os.remove("test_expenses.xlsx")
