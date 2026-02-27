"""
Twilio Service for SMS and Voice Call Alerts
"""

import os
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from datetime import datetime
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TwilioService:
    """
    Service for sending SMS and making voice calls using Twilio API
    """
    
    def __init__(self, account_sid=None, auth_token=None, phone_number=None):
        """
        Initialize Twilio service
        
        Args:
            account_sid: Twilio Account SID
            auth_token: Twilio Auth Token
            phone_number: Twilio phone number (sender)
        """
        # Get credentials from environment or parameters
        self.account_sid = account_sid or os.environ.get('TWILIO_ACCOUNT_SID')
        self.auth_token = auth_token or os.environ.get('TWILIO_AUTH_TOKEN')
        self.phone_number = phone_number or os.environ.get('TWILIO_PHONE_NUMBER')
        
        # Initialize client if credentials are available
        self.client = None
        if self.account_sid and self.auth_token:
            try:
                self.client = Client(self.account_sid, self.auth_token)
                logger.info("Twilio client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize Twilio client: {e}")
        else:
            logger.warning("Twilio credentials not found. Alerts will be simulated.")
    
    def is_configured(self):
        """Check if Twilio is properly configured"""
        return self.client is not None and self.phone_number
    
    def send_sms(self, to_number, message, media_url=None):
        """
        Send SMS alert
        
        Args:
            to_number: Recipient phone number (E.164 format)
            message: SMS message body
            media_url: Optional URL to media (image)
            
        Returns:
            Dict with status and message SID
        """
        if not self.is_configured():
            logger.warning("Twilio not configured. Simulating SMS.")
            return {
                'success': True,
                'simulated': True,
                'sid': 'SIMULATED',
                'message': message
            }
        
        try:
            # Format phone number if needed
            if not to_number.startswith('+'):
                to_number = '+' + to_number
            
            # Send message
            message_params = {
                'body': message,
                'from_': self.phone_number,
                'to': to_number
            }
            
            if media_url:
                message_params['media_url'] = [media_url]
            
            msg = self.client.messages.create(**message_params)
            
            logger.info(f"SMS sent successfully. SID: {msg.sid}")
            
            return {
                'success': True,
                'simulated': False,
                'sid': msg.sid,
                'status': msg.status,
                'message': message
            }
            
        except TwilioRestException as e:
            logger.error(f"Twilio SMS error: {e}")
            return {
                'success': False,
                'error': str(e),
                'code': e.code
            }
        except Exception as e:
            logger.error(f"Failed to send SMS: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def make_call(self, to_number, message=None, twiml_url=None):
        """
        Make voice call alert
        
        Args:
            to_number: Recipient phone number (E.164 format)
            message: Message to speak (will be converted to TwiML)
            twiml_url: URL to TwiML instructions (alternative to message)
            
        Returns:
            Dict with status and call SID
        """
        if not self.is_configured():
            logger.warning("Twilio not configured. Simulating call.")
            return {
                'success': True,
                'simulated': True,
                'sid': 'SIMULATED',
                'message': message
            }
        
        try:
            # Format phone number if needed
            if not to_number.startswith('+'):
                to_number = '+' + to_number
            
            # Create TwiML for voice message
            if message and not twiml_url:
                from twilio.twiml.voice_response import VoiceResponse
                twiml = VoiceResponse()
                twiml.say(message, voice='alice')
                twiml.pause(length=1)
                twiml.say("Please check your phone for location details.", voice='alice')
                
                call_params = {
                    'twiml': str(twiml),
                    'from_': self.phone_number,
                    'to': to_number
                }
            elif twiml_url:
                call_params = {
                    'url': twiml_url,
                    'from_': self.phone_number,
                    'to': to_number
                }
            else:
                return {
                    'success': False,
                    'error': 'Either message or twiml_url must be provided'
                }
            
            # Make call
            call = self.client.calls.create(**call_params)
            
            logger.info(f"Call initiated successfully. SID: {call.sid}")
            
            return {
                'success': True,
                'simulated': False,
                'sid': call.sid,
                'status': call.status,
                'message': message
            }
            
        except TwilioRestException as e:
            logger.error(f"Twilio call error: {e}")
            return {
                'success': False,
                'error': str(e),
                'code': e.code
            }
        except Exception as e:
            logger.error(f"Failed to make call: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def send_whatsapp(self, to_number, message, media_url=None):
        """
        Send WhatsApp message (if Twilio WhatsApp is configured)
        
        Args:
            to_number: Recipient WhatsApp number
            message: Message body
            media_url: Optional media URL
            
        Returns:
            Dict with status
        """
        if not self.is_configured():
            logger.warning("Twilio not configured. Simulating WhatsApp.")
            return {
                'success': True,
                'simulated': True,
                'message': message
            }
        
        try:
            # Format for WhatsApp
            if not to_number.startswith('whatsapp:'):
                to_number = f'whatsapp:{to_number}'
            
            from_whatsapp = f'whatsapp:{self.phone_number}'
            
            message_params = {
                'body': message,
                'from_': from_whatsapp,
                'to': to_number
            }
            
            if media_url:
                message_params['media_url'] = [media_url]
            
            msg = self.client.messages.create(**message_params)
            
            logger.info(f"WhatsApp message sent. SID: {msg.sid}")
            
            return {
                'success': True,
                'simulated': False,
                'sid': msg.sid,
                'status': msg.status
            }
            
        except Exception as e:
            logger.error(f"Failed to send WhatsApp: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_message_status(self, message_sid):
        """
        Get status of sent message
        
        Args:
            message_sid: Message SID
            
        Returns:
            Message status
        """
        if not self.is_configured():
            return {'status': 'simulated'}
        
        try:
            message = self.client.messages(message_sid).fetch()
            return {
                'status': message.status,
                'date_sent': message.date_sent,
                'error_message': message.error_message
            }
        except Exception as e:
            logger.error(f"Failed to get message status: {e}")
            return {'error': str(e)}
    
    def get_call_status(self, call_sid):
        """
        Get status of call
        
        Args:
            call_sid: Call SID
            
        Returns:
            Call status
        """
        if not self.is_configured():
            return {'status': 'simulated'}
        
        try:
            call = self.client.calls(call_sid).fetch()
            return {
                'status': call.status,
                'duration': call.duration,
                'price': call.price
            }
        except Exception as e:
            logger.error(f"Failed to get call status: {e}")
            return {'error': str(e)}


class AlertManager:
    """
    Manages accident alerts and notifications
    """
    
    def __init__(self, twilio_service, db_session):
        """
        Initialize alert manager
        
        Args:
            twilio_service: TwilioService instance
            db_session: Database session
        """
        self.twilio = twilio_service
        self.db = db_session
    
    def create_alert_message(self, accident_data, location_name):
        """
        Create formatted alert message
        
        Args:
            accident_data: Accident information dict
            location_name: Location name
            
        Returns:
            Formatted message string
        """
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        severity = accident_data.get('severity', 'UNKNOWN')
        confidence = accident_data.get('confidence', 0)
        
        # Create Google Maps link
        lat = accident_data.get('latitude', 0)
        lng = accident_data.get('longitude', 0)
        maps_link = f"https://maps.google.com/?q={lat},{lng}"
        
        message = f"""🚨 EMERGENCY ALERT 🚨

Accident Detected!
Location: {location_name}
Time: {timestamp}
Severity: {severity}
Confidence: {confidence:.1%}

View Location: {maps_link}

Please respond immediately.
"""
        return message
    
    def create_voice_message(self, location_name):
        """
        Create voice message for call
        
        Args:
            location_name: Location name
            
        Returns:
            Voice message string
        """
        return f"Emergency Alert. An accident has been detected at {location_name}. Please check immediately. A message with location details has been sent to your phone."
    
    def send_emergency_alerts(self, accident_id, contacts, accident_data, location_name, image_url=None):
        """
        Send emergency alerts to all contacts
        
        Args:
            accident_id: Accident log ID
            contacts: List of EmergencyContact objects
            accident_data: Accident information
            location_name: Location name
            image_url: Optional image URL
            
        Returns:
            List of alert results
        """
        from database.models import AlertHistory
        
        results = []
        
        # Create messages
        sms_message = self.create_alert_message(accident_data, location_name)
        voice_message = self.create_voice_message(location_name)
        
        for contact in contacts:
            if not contact.is_active:
                continue
            
            # Send SMS
            sms_result = self.twilio.send_sms(
                contact.phone,
                sms_message,
                media_url=image_url
            )
            
            # Log SMS alert
            sms_alert = AlertHistory(
                accident_id=accident_id,
                contact_id=contact.id,
                alert_type='SMS',
                status='SENT' if sms_result['success'] else 'FAILED',
                response=str(sms_result)
            )
            self.db.add(sms_alert)
            
            results.append({
                'contact': contact.name,
                'type': 'SMS',
                'result': sms_result
            })
            
            # Make voice call
            call_result = self.twilio.make_call(
                contact.phone,
                message=voice_message
            )
            
            # Log call alert
            call_alert = AlertHistory(
                accident_id=accident_id,
                contact_id=contact.id,
                alert_type='CALL',
                status='SENT' if call_result['success'] else 'FAILED',
                response=str(call_result)
            )
            self.db.add(call_alert)
            
            results.append({
                'contact': contact.name,
                'type': 'CALL',
                'result': call_result
            })
        
        # Commit all alerts
        self.db.commit()
        
        return results


# Test function
def test_twilio_service():
    """Test Twilio service"""
    service = TwilioService()
    
    print(f"Twilio configured: {service.is_configured()}")
    
    # Test SMS
    result = service.send_sms(
        '+1234567890',
        'Test emergency alert from Accident Detection System'
    )
    print(f"SMS Result: {result}")
    
    # Test Call
    result = service.make_call(
        '+1234567890',
        message='Test emergency call from Accident Detection System'
    )
    print(f"Call Result: {result}")


if __name__ == '__main__':
    test_twilio_service()
