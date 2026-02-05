"""
Supabase Authentication Integration for Youth Times
Handles Google OAuth through Supabase Auth
"""

import os
from supabase import create_client, Client
from flask import current_app, request, session
import logging

logger = logging.getLogger(__name__)

class SupabaseAuth:
    """Supabase Authentication handler"""
    
    def __init__(self):
        self.client = None
        self.init_supabase()
    
    def init_supabase(self):
        """Initialize Supabase client"""
        try:
            supabase_url = os.getenv('SUPABASE_URL')
            supabase_anon_key = os.getenv('SUPABASE_ANON_KEY')
            
            if not supabase_url or not supabase_anon_key:
                logger.warning("Supabase credentials not configured")
                return None
            
            self.client: Client = create_client(supabase_url, supabase_anon_key)
            logger.info("✅ Supabase client initialized")
            return self.client
            
        except Exception as e:
            logger.error(f"Failed to initialize Supabase client: {str(e)}")
            return None
    
    def get_google_oauth_url(self, redirect_to=None):
        """Get Google OAuth URL from Supabase"""
        try:
            if not self.client:
                return None
            
            # Build redirect URL for your application
            redirect_url = f"{request.host_url.rstrip('/')}/auth/supabase/callback"
            if redirect_to:
                redirect_url += f"?redirect_to={redirect_to}"
            
            # Get Google OAuth URL from Supabase
            response = self.client.auth.sign_in_with_oauth({
                "provider": "google",
                "options": {
                    "redirect_to": redirect_url
                }
            })
            
            return response.url
            
        except Exception as e:
            logger.error(f"Failed to get Google OAuth URL: {str(e)}")
            return None
    
    def handle_oauth_callback(self, access_token, refresh_token):
        """Handle OAuth callback from Supabase"""
        try:
            if not self.client:
                return None
            
            # Set the session with tokens
            session_response = self.client.auth.set_session(access_token, refresh_token)
            
            if session_response.user:
                user_data = {
                    'id': session_response.user.id,
                    'email': session_response.user.email,
                    'name': session_response.user.user_metadata.get('name', ''),
                    'picture': session_response.user.user_metadata.get('picture', ''),
                    'provider': 'google'
                }
                return user_data
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to handle OAuth callback: {str(e)}")
            return None
    
    def sign_out(self):
        """Sign out from Supabase"""
        try:
            if self.client:
                self.client.auth.sign_out()
            return True
        except Exception as e:
            logger.error(f"Failed to sign out: {str(e)}")
            return False

# Global Supabase auth instance
supabase_auth = SupabaseAuth()