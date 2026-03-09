"""
Smart Accident Detection & Emergency Alert System
Main Flask Application
"""

import os
import sys
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify, Response, session, redirect, url_for, flash
from flask_cors import CORS
from functools import wraps

# Optional imports for Vercel compatibility
try:
    import cv2
    import numpy as np
    CV_AVAILABLE = True
except ImportError:
    CV_AVAILABLE = False
    print("Warning: OpenCV not available. Video processing disabled.")

try:
    from flask_socketio import SocketIO, emit
    SOCKETIO_AVAILABLE = True
except ImportError:
    SOCKETIO_AVAILABLE = False
    print("Warning: Flask-SocketIO not available. Real-time updates disabled.")

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import configuration
from config import (
    BASE_DIR, UPLOAD_FOLDER, MAX_CONTENT_LENGTH,
    TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER,
    ACCIDENT_CONFIDENCE_THRESHOLD, CONFIRMATION_FRAMES, CONFIRMATION_DELAY,
    SEVERITY_LEVELS
)

# Import database models
from database.models import db, User, CCTVCamera, EmergencyContact, AccidentLog, AlertHistory, DetectionConfig

# Import accident detection (optional for Vercel)
try:
    from models.accident_detector import AccidentDetector, VideoProcessor
    DETECTOR_AVAILABLE = True
except ImportError:
    DETECTOR_AVAILABLE = False
    AccidentDetector = None
    VideoProcessor = None
    print("Warning: Accident detector not available. Using mock mode.")

# Import alert service
from alerts.twilio_service import TwilioService, AlertManager

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///accident_detection.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# Session configuration
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# Initialize extensions
db.init_app(app)
CORS(app)

# Initialize SocketIO only if available
if SOCKETIO_AVAILABLE:
    socketio = SocketIO(app, cors_allowed_origins="*")
else:
    socketio = None

# Initialize services
twilio_service = TwilioService(
    account_sid=TWILIO_ACCOUNT_SID,
    auth_token=TWILIO_AUTH_TOKEN,
    phone_number=TWILIO_PHONE_NUMBER
)

# Global detector instance
accident_detector = None
video_processor = None
current_camera_id = None

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def login_required(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def handle_accident_detected(detection_result, frame):
    """
    Callback function when accident is confirmed
    """
    global current_camera_id
    
    with app.app_context():
        try:
            # Get camera info
            camera = CCTVCamera.query.get(current_camera_id)
            if not camera:
                print("Camera not found")
                return
            
            # Save accident image (if CV available)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            image_filename = f"accident_{current_camera_id}_{timestamp}.jpg"
            image_path = os.path.join(UPLOAD_FOLDER, image_filename)
            if CV_AVAILABLE and frame is not None:
                cv2.imwrite(image_path, frame)
            
            # Create accident log
            accident = AccidentLog(
                camera_id=current_camera_id,
                severity=detection_result['severity'],
                confidence=detection_result['confidence'],
                image_path=image_path,
                latitude=camera.latitude,
                longitude=camera.longitude,
                status='CONFIRMED',
                vehicle_count=detection_result['vehicle_count'],
                description=f"Accident detected with {detection_result['confidence']:.1%} confidence"
            )
            db.session.add(accident)
            db.session.commit()
            
            # Get active emergency contacts
            contacts = EmergencyContact.query.filter_by(is_active=True).order_by(EmergencyContact.priority).all()
            
            # Send alerts
            alert_manager = AlertManager(twilio_service, db.session)
            image_url = None  # Could upload to cloud and get URL
            
            results = alert_manager.send_emergency_alerts(
                accident.id,
                contacts,
                {
                    'severity': detection_result['severity'],
                    'confidence': detection_result['confidence'],
                    'latitude': camera.latitude,
                    'longitude': camera.longitude
                },
                camera.location,
                image_url
            )
            
            # Emit WebSocket event (if available)
            if socketio:
                socketio.emit('accident_alert', {
                    'accident_id': accident.id,
                    'camera_id': current_camera_id,
                    'camera_name': camera.name,
                    'location': camera.location,
                    'severity': detection_result['severity'],
                    'confidence': detection_result['confidence'],
                    'timestamp': datetime.now().isoformat(),
                    'image_path': image_filename,
                    'alerts_sent': len(results)
                })
            
            print(f"Accident logged and alerts sent. ID: {accident.id}")
            
        except Exception as e:
            print(f"Error handling accident detection: {e}")
            db.session.rollback()


# ==================== Routes ====================

@app.route('/')
def index():
    """Home page - redirect to login or dashboard"""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            session.permanent = True
            session['user_id'] = user.id
            session['username'] = user.username
            user.last_login = datetime.utcnow()
            db.session.commit()
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard"""
    cameras = CCTVCamera.query.all()
    recent_accidents = AccidentLog.query.order_by(AccidentLog.timestamp.desc()).limit(10).all()
    contacts = EmergencyContact.query.filter_by(is_active=True).all()
    
    return render_template('dashboard.html',
                         cameras=cameras,
                         recent_accidents=recent_accidents,
                         contacts=contacts,
                         twilio_configured=twilio_service.is_configured())


@app.route('/cameras')
@login_required
def cameras():
    """Camera management page"""
    all_cameras = CCTVCamera.query.all()
    return render_template('cameras.html', cameras=all_cameras)


@app.route('/contacts')
@login_required
def contacts():
    """Emergency contacts page"""
    all_contacts = EmergencyContact.query.all()
    return render_template('contacts.html', contacts=all_contacts)


@app.route('/logs')
@login_required
def logs():
    """Accident logs page"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    accidents = AccidentLog.query.order_by(AccidentLog.timestamp.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('logs.html', accidents=accidents)


@app.route('/settings')
@login_required
def settings():
    """Settings page"""
    config = DetectionConfig.query.first()
    return render_template('settings.html', config=config)


# ==================== API Routes ====================

@app.route('/api/cameras', methods=['GET', 'POST'])
@login_required
def api_cameras():
    """Camera API"""
    if request.method == 'GET':
        cameras = CCTVCamera.query.all()
        return jsonify([camera.to_dict() for camera in cameras])
    
    elif request.method == 'POST':
        data = request.json
        camera = CCTVCamera(
            name=data['name'],
            location=data['location'],
            latitude=data['latitude'],
            longitude=data['longitude'],
            stream_url=data['stream_url'],
            description=data.get('description', '')
        )
        db.session.add(camera)
        db.session.commit()
        return jsonify(camera.to_dict()), 201


@app.route('/api/cameras/<int:camera_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_camera(camera_id):
    """Single camera API"""
    camera = CCTVCamera.query.get_or_404(camera_id)
    
    if request.method == 'GET':
        return jsonify(camera.to_dict())
    
    elif request.method == 'PUT':
        data = request.json
        camera.name = data.get('name', camera.name)
        camera.location = data.get('location', camera.location)
        camera.latitude = data.get('latitude', camera.latitude)
        camera.longitude = data.get('longitude', camera.longitude)
        camera.stream_url = data.get('stream_url', camera.stream_url)
        camera.status = data.get('status', camera.status)
        db.session.commit()
        return jsonify(camera.to_dict())
    
    elif request.method == 'DELETE':
        db.session.delete(camera)
        db.session.commit()
        return jsonify({'message': 'Camera deleted'})


@app.route('/api/contacts', methods=['GET', 'POST'])
@login_required
def api_contacts():
    """Emergency contacts API"""
    if request.method == 'GET':
        contacts = EmergencyContact.query.all()
        return jsonify([contact.to_dict() for contact in contacts])
    
    elif request.method == 'POST':
        data = request.json
        contact = EmergencyContact(
            name=data['name'],
            phone=data['phone'],
            relationship=data['relationship'],
            priority=data.get('priority', 1),
            is_active=data.get('is_active', True)
        )
        db.session.add(contact)
        db.session.commit()
        return jsonify(contact.to_dict()), 201


@app.route('/api/contacts/<int:contact_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_contact(contact_id):
    """Single contact API"""
    contact = EmergencyContact.query.get_or_404(contact_id)
    
    if request.method == 'GET':
        return jsonify(contact.to_dict())
    
    elif request.method == 'PUT':
        data = request.json
        contact.name = data.get('name', contact.name)
        contact.phone = data.get('phone', contact.phone)
        contact.relationship = data.get('relationship', contact.relationship)
        contact.priority = data.get('priority', contact.priority)
        contact.is_active = data.get('is_active', contact.is_active)
        db.session.commit()
        return jsonify(contact.to_dict())
    
    elif request.method == 'DELETE':
        db.session.delete(contact)
        db.session.commit()
        return jsonify({'message': 'Contact deleted'})


@app.route('/api/logs', methods=['GET'])
@login_required
def api_logs():
    """Accident logs API"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    logs = AccidentLog.query.order_by(AccidentLog.timestamp.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'items': [log.to_dict() for log in logs.items],
        'total': logs.total,
        'pages': logs.pages,
        'current_page': page
    })


@app.route('/api/detection/start', methods=['POST'])
@login_required
def start_detection():
    """Start accident detection on camera"""
    global accident_detector, video_processor, current_camera_id
    
    # Check if detector is available
    if not DETECTOR_AVAILABLE:
        return jsonify({
            'status': 'error',
            'message': 'Accident detection not available in serverless mode. Deploy on a VPS for full functionality.'
        }), 503
    
    data = request.json
    camera_id = data.get('camera_id')
    
    camera = CCTVCamera.query.get_or_404(camera_id)
    current_camera_id = camera_id
    
    # Initialize detector
    if accident_detector is None:
        accident_detector = AccidentDetector(
            confidence_threshold=ACCIDENT_CONFIDENCE_THRESHOLD
        )
    
    # Stop existing processor
    if video_processor:
        video_processor.stop()
    
    # Start new processor
    video_processor = VideoProcessor(
        detector=accident_detector,
        callback=handle_accident_detected
    )
    
    # Parse stream URL (0 for webcam, or path/URL)
    stream_source = camera.stream_url
    if stream_source == '0':
        stream_source = 0
    
    video_processor.start(
        source=stream_source,
        confirmation_delay=CONFIRMATION_DELAY
    )
    
    return jsonify({
        'status': 'started',
        'camera_id': camera_id,
        'camera_name': camera.name
    })


@app.route('/api/detection/stop', methods=['POST'])
@login_required
def stop_detection():
    """Stop accident detection"""
    global video_processor
    
    if video_processor:
        video_processor.stop()
        video_processor = None
    
    return jsonify({'status': 'stopped'})


@app.route('/api/detection/status', methods=['GET'])
@login_required
def detection_status():
    """Get detection status"""
    global video_processor, current_camera_id
    
    is_running = video_processor is not None and video_processor.is_running
    
    return jsonify({
        'is_running': is_running,
        'camera_id': current_camera_id
    })


@app.route('/api/alerts/test', methods=['POST'])
@login_required
def test_alert():
    """Test alert system"""
    data = request.json
    contact_id = data.get('contact_id')
    alert_type = data.get('type', 'SMS')  # SMS or CALL
    
    contact = EmergencyContact.query.get_or_404(contact_id)
    
    if alert_type == 'SMS':
        result = twilio_service.send_sms(
            contact.phone,
            "Test alert from Accident Detection System. This is a test message."
        )
    else:
        result = twilio_service.make_call(
            contact.phone,
            message="Test emergency call from Accident Detection System. This is a test."
        )
    
    return jsonify(result)


@app.route('/api/stats', methods=['GET'])
@login_required
def api_stats():
    """Get system statistics"""
    total_accidents = AccidentLog.query.count()
    total_cameras = CCTVCamera.query.count()
    active_cameras = CCTVCamera.query.filter_by(status=True).count()
    total_contacts = EmergencyContact.query.filter_by(is_active=True).count()
    
    # Accidents by severity
    severity_counts = {}
    for severity in ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']:
        count = AccidentLog.query.filter_by(severity=severity).count()
        severity_counts[severity] = count
    
    # Recent alerts
    recent_alerts = AlertHistory.query.order_by(AlertHistory.timestamp.desc()).limit(5).all()
    
    return jsonify({
        'total_accidents': total_accidents,
        'total_cameras': total_cameras,
        'active_cameras': active_cameras,
        'total_contacts': total_contacts,
        'severity_counts': severity_counts,
        'recent_alerts': [alert.to_dict() for alert in recent_alerts],
        'twilio_configured': twilio_service.is_configured()
    })


# ==================== Video Stream ====================

def generate_frames():
    """Generate video frames for streaming"""
    global video_processor
    
    while True:
        if video_processor and video_processor.current_frame is not None and CV_AVAILABLE:
            ret, buffer = cv2.imencode('.jpg', video_processor.current_frame)
            if ret:
                frame = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')


@app.route('/video_feed')
@login_required
def video_feed():
    """Video streaming route"""
    if not CV_AVAILABLE:
        return jsonify({'error': 'Video streaming not available in serverless mode'}), 503
    return Response(generate_frames(),
                   mimetype='multipart/x-mixed-replace; boundary=frame')


# ==================== WebSocket Events ====================

if SOCKETIO_AVAILABLE:
    @socketio.on('connect')
    def handle_connect():
        """Handle client connection"""
        print('Client connected')
        emit('connected', {'status': 'connected'})

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle client disconnection"""
        print('Client disconnected')


# ==================== Error Handlers ====================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({'error': 'Internal server error'}), 500


# ==================== Main ====================

# Create database tables on startup (for Vercel)
with app.app_context():
    db.create_all()
    print("Database initialized")

if __name__ == '__main__':
    print("Starting Accident Detection System...")
    print(f"Twilio configured: {twilio_service.is_configured()}")
    
    if SOCKETIO_AVAILABLE:
        socketio.run(app, host='0.0.0.0', port=3000, debug=False)
    else:
        app.run(host='0.0.0.0', port=3000, debug=False)
