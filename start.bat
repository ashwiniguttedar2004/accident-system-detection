@echo off
echo.
echo ╔══════════════════════════════════════════════════════════════╗
echo ║                                                              ║
echo ║     🚨 Smart Accident Detection System                       ║
echo ║     Emergency Alert Platform                                 ║
echo ║                                                              ║
echo ╚══════════════════════════════════════════════════════════════╝
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.8+
    pause
    exit /b 1
)

echo ✅ Python found
echo.

:: Install dependencies
echo 📦 Installing dependencies...
pip install -q flask flask-cors flask-socketio flask-sqlalchemy opencv-python ultralytics twilio numpy pillow

:: Initialize database if not exists
if not exist "accident_detection.db" (
    echo 🗄️  Initializing database...
    cd database
    python init_db.py
    cd ..
)

echo.
echo 🚀 Starting Accident Detection System...
echo.
echo ┌────────────────────────────────────────────────────────────┐
echo │  🌐 Web Interface: http://localhost:5000                   │
echo │  👤 Default Login: admin / admin123                        │
echo │                                                            │
echo │  📹 Add cameras from the Cameras page                      │
echo │  📞 Add emergency contacts to receive alerts               │
echo │  ▶️  Start detection from the Dashboard                     │
echo └────────────────────────────────────────────────────────────┘
echo.
echo Press Ctrl+C to stop the server
echo.

python app.py
