"""
Vercel Serverless Entry Point for Accident Detection System
"""
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import the Flask app
from app import app

# Vercel serverless handler
from http.server import BaseHTTPRequestHandler
from io import BytesIO

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        
        with app.test_client() as client:
            response = client.get(self.path)
            self.wfile.write(response.data)
    
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        
        with app.test_client() as client:
            response = client.post(
                self.path,
                data=body,
                content_type=self.headers.get('Content-Type', 'application/json')
            )
            self.wfile.write(response.data)

# For WSGI compatibility
def application(environ, start_response):
    return app(environ, start_response)
