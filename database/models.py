"""
SQLAlchemy Database Models
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    """Admin user model"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'


class CCTVCamera(db.Model):
    """CCTV Camera model"""
    __tablename__ = 'cctv_cameras'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    stream_url = db.Column(db.String(500), nullable=False)
    status = db.Column(db.Boolean, default=True)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    accidents = db.relationship('AccidentLog', backref='camera', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'location': self.location,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'stream_url': self.stream_url,
            'status': self.status,
            'description': self.description,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<CCTVCamera {self.name}>'


class EmergencyContact(db.Model):
    """Emergency contact model"""
    __tablename__ = 'emergency_contacts'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    relationship = db.Column(db.String(50), nullable=False)
    priority = db.Column(db.Integer, default=1)  # 1 = highest
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    alerts = db.relationship('AlertHistory', backref='contact', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'phone': self.phone,
            'relationship': self.relationship,
            'priority': self.priority,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<EmergencyContact {self.name}>'


class AccidentLog(db.Model):
    """Accident incident log model"""
    __tablename__ = 'accident_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    camera_id = db.Column(db.Integer, db.ForeignKey('cctv_cameras.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    severity = db.Column(db.String(20), nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    confidence = db.Column(db.Float, nullable=False)
    image_path = db.Column(db.String(500))
    video_path = db.Column(db.String(500))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    status = db.Column(db.String(50), default='DETECTED')  # DETECTED, CONFIRMED, RESOLVED, FALSE_POSITIVE
    description = db.Column(db.Text)
    vehicle_count = db.Column(db.Integer, default=0)
    
    # Relationship
    alerts = db.relationship('AlertHistory', backref='accident', lazy=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'camera_id': self.camera_id,
            'camera_name': self.camera.name if self.camera else None,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'severity': self.severity,
            'confidence': self.confidence,
            'image_path': self.image_path,
            'video_path': self.video_path,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'status': self.status,
            'description': self.description,
            'vehicle_count': self.vehicle_count,
            'location': self.camera.location if self.camera else None
        }
    
    def __repr__(self):
        return f'<AccidentLog {self.id} - {self.severity}>'


class AlertHistory(db.Model):
    """Alert history model"""
    __tablename__ = 'alert_history'
    
    id = db.Column(db.Integer, primary_key=True)
    accident_id = db.Column(db.Integer, db.ForeignKey('accident_logs.id'), nullable=False)
    contact_id = db.Column(db.Integer, db.ForeignKey('emergency_contacts.id'), nullable=False)
    alert_type = db.Column(db.String(20), nullable=False)  # SMS, CALL
    status = db.Column(db.String(50), default='PENDING')  # PENDING, SENT, DELIVERED, FAILED
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    response = db.Column(db.Text)
    retry_count = db.Column(db.Integer, default=0)
    
    def to_dict(self):
        return {
            'id': self.id,
            'accident_id': self.accident_id,
            'contact_id': self.contact_id,
            'contact_name': self.contact.name if self.contact else None,
            'contact_phone': self.contact.phone if self.contact else None,
            'alert_type': self.alert_type,
            'status': self.status,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'response': self.response,
            'retry_count': self.retry_count
        }
    
    def __repr__(self):
        return f'<AlertHistory {self.id} - {self.alert_type}>'


class DetectionConfig(db.Model):
    """System configuration model"""
    __tablename__ = 'detection_config'
    
    id = db.Column(db.Integer, primary_key=True)
    confidence_threshold = db.Column(db.Float, default=0.85)
    confirmation_frames = db.Column(db.Integer, default=5)
    confirmation_delay = db.Column(db.Integer, default=3)
    alert_enabled = db.Column(db.Boolean, default=True)
    auto_call_enabled = db.Column(db.Boolean, default=True)
    auto_sms_enabled = db.Column(db.Boolean, default=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'confidence_threshold': self.confidence_threshold,
            'confirmation_frames': self.confirmation_frames,
            'confirmation_delay': self.confirmation_delay,
            'alert_enabled': self.alert_enabled,
            'auto_call_enabled': self.auto_call_enabled,
            'auto_sms_enabled': self.auto_sms_enabled,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
