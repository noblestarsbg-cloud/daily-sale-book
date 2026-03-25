# Deployment Guide - Daily Sale Record Book

## Deploy to Render (Free Tier)

Render offers a free tier that's perfect for this application. Follow these steps:

### Step 1: Prepare Your Repository

1. Initialize a Git repository in your project directory:
```bash
cd ~/Documents/Manus/DailySaleBook
git init
git add .
git commit -m "Initial commit: Daily Sale Record Book"
```

2. Create a GitHub account (if you don't have one) at https://github.com

3. Push your code to GitHub:
```bash
git remote add origin https://github.com/YOUR_USERNAME/daily-sale-book.git
git branch -M main
git push -u origin main
```

### Step 2: Deploy on Render

1. Go to https://render.com and sign up (free account)

2. Click "New +" → "Web Service"

3. Connect your GitHub repository:
   - Click "Connect account" and authorize GitHub
   - Select your `daily-sale-book` repository

4. Configure the deployment:
   - **Name:** `daily-sale-book`
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT`
   - **Plan:** Free

5. Add Environment Variables:
   - Click "Add Environment Variable"
   - Add: `FLASK_ENV` = `production`
   - Add: `FLASK_APP` = `app`

6. Click "Create Web Service"

### Step 3: Set Up Database (PostgreSQL on Render)

1. In Render dashboard, click "New +" → "PostgreSQL"

2. Configure:
   - **Name:** `daily-sale-book-db`
   - **Database:** `salesbook`
   - **User:** `salesbook_user`
   - **Plan:** Free

3. Copy the database connection string (Internal Database URL)

4. Go back to your Web Service settings and add:
   - **Environment Variable:** `DATABASE_URL` = (paste the connection string)

### Step 4: Update Your Application

Update `app.py` to use the Render database:

```python
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)

# Use DATABASE_URL from Render environment
database_url = os.environ.get('DATABASE_URL', 'sqlite:///data/salesbook.db')

# For PostgreSQL, replace sqlite with postgresql
if database_url.startswith('sqlite'):
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    # PostgreSQL connection
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url.replace('postgres://', 'postgresql://')

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
```

### Step 5: Deploy

1. Push your changes to GitHub:
```bash
git add .
git commit -m "Update for Render deployment"
git push
```

2. Render will automatically deploy your changes

3. Once deployment is complete, you'll get a public URL like:
   `https://daily-sale-book.onrender.com`

### Step 6: Initialize Database

1. Access your deployed app at the provided URL

2. The database will be created automatically on first access

3. Register with `noblestarsbg@gmail.com` to create your admin account

### Important Notes

- **Free Tier Limitations:**
  - Web service spins down after 15 minutes of inactivity
  - First request after spin-down takes 30 seconds
  - Database is limited to 256 MB
  - 100 GB/month bandwidth

- **To Keep Service Active:**
  - Use a monitoring service like UptimeRobot (free) to ping your app every 15 minutes
  - Visit https://uptimerobot.com and create a free account
  - Add your Render URL as a monitor

### Troubleshooting

- **Deployment fails:** Check the build logs in Render dashboard
- **Database connection error:** Verify DATABASE_URL environment variable is set
- **App crashes:** Check the logs in Render dashboard for error messages

### Next Steps

Once deployed, you can:
- Access from anywhere: `https://your-app-name.onrender.com`
- Share the link with your team
- Use the local app for backup/offline access

For more help, visit: https://render.com/docs
