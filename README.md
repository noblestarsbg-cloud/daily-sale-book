# Daily Sale Record Book

A full-featured desktop web application for managing daily sales records, work reports, analytics, and monthly reporting — built with Python + Flask, runs locally in your browser.

---

## Quick Start

### Option 1: Double-click launcher (easiest)
1. Open **Finder** → navigate to `Documents/Manus/DailySaleBook/`
2. Right-click `launch.sh` → **Open With** → **Terminal**
3. The app opens automatically in your browser at **http://127.0.0.1:5050**

### Option 2: Terminal
```bash
cd ~/Documents/Manus/DailySaleBook
./launch.sh
```

### Default Login
| Username | Password | Role       |
|----------|----------|------------|
| admin    | admin123 | Supervisor |

---

## Features

### Sales Management
- **New Sale**: Add sales with multiple line items, customer info, discount
- **Sales List**: Filter by date range and status, paginated view
- **Sale Detail**: Full breakdown with print support
- **Edit/Delete**: Modify or remove records

### Approval Workflow (Supervisor)
- Staff submit sales as "pending"
- Supervisor reviews and approves or rejects
- Approved sales are locked from staff edits

### Daily Work Done Report
- Staff submit daily work reports: tasks done, challenges, plan for tomorrow
- Track hours worked per day
- Supervisor can review and add feedback notes

### Daily Summary
- View all sales for any selected date
- Revenue totals, product breakdown
- Print-ready view

### Analytics
- Monthly revenue bar chart (daily breakdown)
- Sales count line chart
- Revenue by category (doughnut chart)
- Top 10 products table
- Staff performance comparison (supervisor only)

### Monthly Report
- Full month overview: daily sales breakdown table
- Work reports summary with total hours
- Export to **PDF** or **Excel**

### Export
- **Excel (.xlsx)**: Sales records + sale items (two sheets)
- **PDF**: Formatted monthly report with tables
- **Excel**: Work reports export

### User Management (Supervisor)
- View all users
- Activate/deactivate accounts
- Change user roles (staff ↔ supervisor)

### Product Catalog
- Add products with SKU, category, price, unit
- Auto-fill prices in sale form when selecting products

---

## File Structure

```
DailySaleBook/
├── app.py              # Main Flask application
├── launch.sh           # Startup script
├── data/
│   └── salesbook.db    # SQLite database (auto-created)
├── static/
│   ├── css/style.css   # Stylesheet
│   └── js/app.js       # JavaScript
└── templates/          # HTML templates
    ├── base.html
    ├── dashboard.html
    ├── sales_list.html
    ├── sale_form.html
    ├── sale_detail.html
    ├── approvals.html
    ├── work_reports.html
    ├── work_report_form.html
    ├── analytics.html
    ├── monthly_report.html
    ├── daily_summary.html
    ├── products.html
    ├── product_form.html
    ├── users.html
    ├── profile.html
    ├── login.html
    └── register.html
```

---

## Sync Between Computers

The database is stored in `data/salesbook.db`. To sync:
- **iCloud Drive**: Move the `DailySaleBook` folder to iCloud Drive
- **Dropbox/OneDrive**: Same approach — place folder in synced directory
- **Shared Network Drive**: Point multiple computers to the same folder

> **Note**: Only one instance should write at a time to avoid conflicts.

---

## Stopping the App

Press **Ctrl+C** in the Terminal window where the app is running.

---

## Requirements

- macOS with Python 3.9+
- Required packages (auto-installed by launch.sh):
  - flask, flask-sqlalchemy, flask-login, flask-cors
  - openpyxl, reportlab, werkzeug
