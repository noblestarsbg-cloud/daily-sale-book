import os
import openpyxl
from datetime import date, datetime
from app import app, db, SaleRecord, SaleItem, User, Product, CashTransaction

def parse_date(date_val):
    if isinstance(date_val, (date, datetime)):
        return date_val.date() if isinstance(date_val, datetime) else date_val
    
    date_str = str(date_val).strip().split(' ')[0]
    for fmt in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None

def get_or_create_product(name):
    p = Product.query.filter_by(name=name).first()
    if not p:
        p = Product(name=name, category="Services", unit_price=0.0, unit="pcs")
        db.session.add(p)
        db.session.flush()
    return p

def import_sale_xlsx(filepath):
    print(f"Starting import from {filepath}...")
    with app.app_context():
        admin = User.query.filter_by(username="admin").first()
        if not admin:
            print("Error: Admin user not found.")
            return

        wb = openpyxl.load_workbook(filepath, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(min_row=2, values_only=True))
        
        imported_count = 0
        error_count = 0
        
        # Map the 'title' column to our fixed product names or categories
        title_map = {
            "airticket": "airticket",
            "hotel": "hotel",
            "service": "general service",
            "car rental": "car rental",
            "busticket": "bus ticket",
            "Real Estate": "estate service",
            "airticket/date change": "airticket/date change"
        }

        for i, row in enumerate(rows):
            # Date, Description, Amount, Origin Price, Balance, title
            raw_date, desc, amount, origin_price, balance, title = row
            
            if not raw_date:
                continue
                
            sale_date = parse_date(raw_date)
            if not sale_date:
                print(f"Row {i+2}: Failed to parse date '{raw_date}'")
                error_count += 1
                continue
            
            # Map title to product name
            product_name = title_map.get(title, title if title else "general service")
            product = get_or_create_product(product_name)
            
            try:
                # Create Sale Record
                sale = SaleRecord(
                    user_id=admin.id,
                    sale_date=sale_date,
                    customer_name="Imported Customer",
                    notes=str(desc) if desc else "",
                    discount=0.0,
                    status="approved",
                    approved_by=admin.id,
                    approved_at=datetime.utcnow()
                )
                db.session.add(sale)
                db.session.flush()
                
                # Create Sale Item
                item = SaleItem(
                    sale_id=sale.id,
                    product_id=product.id,
                    product_name=product.name,
                    quantity=1.0,
                    unit_price=float(amount) if amount else 0.0,
                    unit=product.unit
                )
                db.session.add(item)
                
                # Add to Cash Book
                ct = CashTransaction(
                    trans_date=sale_date,
                    type="Income",
                    category="Sales",
                    description=f"Imported Sale: {desc}",
                    amount=float(amount) if amount else 0.0,
                    reference_id=f"SALE-{sale.id}"
                )
                db.session.add(ct)
                
                imported_count += 1
            except Exception as e:
                print(f"Row {i+2}: Error importing - {e}")
                error_count += 1
                db.session.rollback()
                continue
        
        db.session.commit()
        print(f"Import finished. Successfully imported: {imported_count}, Errors: {error_count}")

if __name__ == "__main__":
    # The file is at /home/ubuntu/upload/Sale.xlsx in the sandbox
    # But we need to access it from the desktop mount if we were running on desktop.
    # However, the user attached it to the sandbox.
    import_sale_xlsx("Sale.xlsx")
