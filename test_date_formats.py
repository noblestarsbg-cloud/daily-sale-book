import os
import openpyxl
from datetime import date, datetime
from app import app, db, SaleRecord, SaleItem, User

def create_test_excel(filename, date_values):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Date", "Customer", "Product", "Qty", "Price", "Discount", "Notes"])
    for d in date_values:
        ws.append([d, "Test Customer", "airticket", 1, 500, 10, f"Test with date {d}"])
    wb.save(filename)

def test_import_dates(filename):
    print(f"Testing import from {filename}...")
    with app.app_context():
        admin = User.query.filter_by(username="admin").first()
        wb = openpyxl.load_workbook(filename)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        
        imported_count = 0
        for row in rows:
            if not row[0]: continue
            try:
                # Replicating the logic from app.py
                if isinstance(row[0], (date, datetime)):
                    sale_date = row[0].date() if isinstance(row[0], datetime) else row[0]
                else:
                    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d"):
                        try:
                            sale_date = datetime.strptime(str(row[0]).split(' ')[0], fmt).date()
                            break
                        except ValueError:
                            continue
                    else:
                        print(f"Failed to parse date: {row[0]}")
                        continue
                
                sale = SaleRecord(user_id=admin.id, sale_date=sale_date, customer_name=str(row[1]), discount=float(row[5]), status="approved")
                db.session.add(sale)
                db.session.flush()
                item = SaleItem(sale_id=sale.id, product_name=str(row[2]), quantity=float(row[3]), unit_price=float(row[4]))
                db.session.add(item)
                imported_count += 1
                print(f"Successfully imported date: {row[0]} as {sale_date}")
            except Exception as e:
                print(f"Error processing row with date {row[0]}: {e}")
        
        db.session.commit()
        print(f"Total imported: {imported_count}")

if __name__ == "__main__":
    test_dates = [
        "2024-01-01",
        "15/02/2024",
        "03/20/2024",
        "2024/05/10",
        "2024-06-15 10:30:00", # Date with time string
        date(2024, 7, 4),      # Python date object (Excel often provides this)
        datetime(2024, 8, 12, 14, 0) # Python datetime object
    ]
    filename = "test_dates.xlsx"
    create_test_excel(filename, test_dates)
    test_import_dates(filename)
    os.remove(filename)
