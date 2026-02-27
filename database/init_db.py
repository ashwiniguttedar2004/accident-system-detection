"""
Database initialization script
"""

import os
import sys

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask
from database.models import db, User, CCTVCamera, EmergencyContact, DetectionConfig
from werkzeug.security import generate_password_hash

def init_database():
    """Initialize database with tables and sample data"""
    
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///accident_detection.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    
    with app.app_context():
        # Create all tables
        print("Creating database tables...")
        db.create_all()
        
        # Check if admin user exists
        if not User.query.filter_by(username='admin').first():
            print("Creating admin user...")
            admin = User(
                username='admin',
                email='admin@accidentdetection.com'
            )
            admin.set_password('admin123')
            db.session.add(admin)
        
        # Add sample CCTV cameras
        if not CCTVCamera.query.first():
            print("Adding sample CCTV cameras...")
            cameras = [
                CCTVCamera(
                    name='Highway Junction 1',
                    location='Main Highway KM 45, Northbound',
                    latitude=28.6139,
                    longitude=77.2090,
                    stream_url='0',  # Default webcam for testing
                    description='Main highway intersection camera'
                ),
                CCTVCamera(
                    name='City Center Intersection',
                    location='Central Market Road, Downtown',
                    latitude=28.6229,
                    longitude=77.2100,
                    stream_url='http://example.com/stream2',
                    description='Busy city center intersection'
                ),
                CCTVCamera(
                    name='Bridge Entry Point',
                    location='River Bridge South Entry',
                    latitude=28.6000,
                    longitude=77.2200,
                    stream_url='http://example.com/stream3',
                    description='Bridge entry monitoring'
                )
            ]
            db.session.add_all(cameras)
        
        # Add sample emergency contacts
        if not EmergencyContact.query.first():
            print("Adding sample emergency contacts...")
            contacts = [
                EmergencyContact(
                    name='Police Control Room',
                    phone='+91100',
                    relationship='Emergency Service',
                    priority=1
                ),
                EmergencyContact(
                    name='Ambulance Service',
                    phone='+91108',
                    relationship='Medical Emergency',
                    priority=2
                ),
                EmergencyContact(
                    name='Traffic Control',
                    phone='+91103',
                    relationship='Traffic Department',
                    priority=3
                )
            ]
            db.session.add_all(contacts)
        
        # Add default configuration
        if not DetectionConfig.query.first():
            print("Adding default configuration...")
            config = DetectionConfig()
            db.session.add(config)
        
        # Commit all changes
        db.session.commit()
        print("\nDatabase initialized successfully!")
        print("\nDefault login credentials:")
        print("  Username: admin")
        print("  Password: admin123")
        print("\nIMPORTANT: Change default password in production!")

if __name__ == '__main__':
    init_database()
