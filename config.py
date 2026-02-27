"""
Configuration settings for Accident Detection System
"""

import os
from datetime import timedelta

# Base directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Database
SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
    'sqlite:///' + os.path.join(BASE_DIR, 'accident_detection.db')
SQLALCHEMY_TRACK_MODIFICATIONS = False

# Flask settings
SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-change-in-production'
PERMANENT_SESSION_LIFETIME = timedelta(hours=24)

# File uploads
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size

# Twilio Configuration
TWILIO_ACCOUNT_SID = os.environ.get('TWILIO_ACCOUNT_SID') or 'your-account-sid'
TWILIO_AUTH_TOKEN = os.environ.get('TWILIO_AUTH_TOKEN') or 'your-auth-token'
TWILIO_PHONE_NUMBER = os.environ.get('TWILIO_PHONE_NUMBER') or 'your-twilio-number'

# Accident Detection Settings
ACCIDENT_CONFIDENCE_THRESHOLD = 0.85  # 85% confidence required
CONFIRMATION_FRAMES = 5  # Number of consecutive frames to confirm accident
CONFIRMATION_DELAY = 3  # Seconds to wait for confirmation

# Severity Levels
SEVERITY_LEVELS = {
    'LOW': {'color': '#22c55e', 'description': 'Minor incident'},
    'MEDIUM': {'color': '#f59e0b', 'description': 'Moderate accident'},
    'HIGH': {'color': '#ef4444', 'description': 'Serious accident'},
    'CRITICAL': {'color': '#7f1d1d', 'description': 'Critical emergency'}
}

# Alert Settings
ALERT_RETRY_ATTEMPTS = 3
ALERT_RETRY_DELAY = 5  # seconds between retries

# Camera Settings
DEFAULT_CAMERA_RESOLUTION = (640, 480)
DEFAULT_FPS = 30

# YOLO Model Settings
YOLO_MODEL = 'yolov8n.pt'  # YOLOv8 nano (fastest)
VEHICLE_CLASSES = [2, 3, 5, 7]  # car, motorcycle, bus, truck

# Google Maps
GOOGLE_MAPS_API_KEY = os.environ.get('GOOGLE_MAPS_API_KEY') or ''

# Logging
LOG_LEVEL = os.environ.get('LOG_LEVEL') or 'INFO'
LOG_FILE = os.path.join(BASE_DIR, 'logs', 'app.log')
