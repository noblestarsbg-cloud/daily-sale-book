#!/bin/bash
# Daily Sale Record Book — Launcher
# Double-click this file or run from Terminal

cd "$(dirname "$0")"

echo "========================================"
echo "  Daily Sale Record Book"
echo "========================================"
echo ""

# Get local IP address
LOCAL_IP=$(ipconfig getifaddr en0 || ipconfig getifaddr en1 || hostname -I | awk '{print $1}')
if [ -z "$LOCAL_IP" ]; then
    LOCAL_IP="127.0.0.1"
fi

# Public URL from Manus expose tool
PUBLIC_URL="https://5050-iw5qsh878wuon6cmyjaan-36226464.sg1.manus.computer"

# Check Python
PYTHON="/usr/bin/python3"
if ! command -v $PYTHON &>/dev/null; then
  echo "ERROR: Python 3 not found."
  exit 1
fi

# Check Flask
$PYTHON -c "import flask" 2>/dev/null
if [ $? -ne 0 ]; then
  echo "Installing required packages..."
  $PYTHON -m pip install flask flask-sqlalchemy flask-login flask-cors openpyxl reportlab werkzeug --user
fi

echo "Starting application..."
echo "Local URL: http://127.0.0.1:5050"
echo "Network URL: http://$LOCAL_IP:5050"
echo "Public URL: $PUBLIC_URL"
echo "----------------------------------------"
echo "Registration restricted to: noblestarsbg@gmail.com"
echo "----------------------------------------"
echo ""

# Kill any existing instances
pkill -f "python3 app.py" || true

# Start the Flask app in the background
nohup $PYTHON app.py > /tmp/flask.log 2>&1 &

# Wait for the app to start
sleep 3

# Try to open in a dedicated window using Chrome/Chromium app mode
CHROME_PATH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
EDGE_PATH="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"

if [ -f "$CHROME_PATH" ]; then
    "$CHROME_PATH" --app="http://$LOCAL_IP:5050" &
elif [ -f "$EDGE_PATH" ]; then
    "$EDGE_PATH" --app="http://$LOCAL_IP:5050" &
else
    # Fallback to default browser if no Chrome/Edge found
    open "http://$LOCAL_IP:5050"
fi

echo "Daily Sale Record Book is starting in a dedicated window..."
echo "Network access enabled at: http://$LOCAL_IP:5050"
echo "Public access enabled at: $PUBLIC_URL"
echo "Press Ctrl+C in this terminal to stop the server if needed."
echo ""

# Keep the terminal open to show logs if needed
tail -f /tmp/flask.log
