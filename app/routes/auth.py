from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, session, jsonify
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, login_required, current_user
from .. import db, login_manager, oauth  # import oauth
from ..models import User, Article
from ..supabase_auth import supabase_auth
import logging
import os
import smtplib
from email.mime.text import MIMEText
import itsdangerous
from itsdangerous import URLSafeTimedSerializer

bp = Blueprint('auth', __name__)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def send_email(to_address, subject, body):
    """Send email with proper error handling"""
    try:
        smtp_server = os.getenv('SMTP_SERVER')
        smtp_port = os.getenv('SMTP_PORT')
        smtp_user = os.getenv('SMTP_USERNAME')
        smtp_pass = os.getenv('SMTP_PASSWORD')
        from_address = os.getenv('EMAIL_SENDER')
        
        if not all([smtp_server, smtp_port, smtp_user, smtp_pass, from_address]):
            print("Email configuration missing. Email not sent.")
            return False
            
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = from_address
        msg['To'] = to_address
        
        with smtplib.SMTP(smtp_server, int(smtp_port)) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Failed to send email: {e}")
        return False

# Helpers for email confirmation
def generate_confirmation_token(email):
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt=current_app.config.get('SECURITY_PASSWORD_SALT'))

def confirm_token(token, expiration=3600):
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        email = serializer.loads(
            token,
            salt=current_app.config.get('SECURITY_PASSWORD_SALT'),
            max_age=expiration
        )
    except itsdangerous.exc.BadSignature:
        return False
    return email

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form.get('email', '').strip()
        password = request.form['password']
        
        # Enhanced validation
        if not email:
            flash('Email address is required for registration.', 'warning')
            return render_template('register.html')
        
        if not username or not password:
            flash('Username and password are required.', 'warning')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'warning')
            return render_template('register.html')
        
        # Check if username or email already exists
        existing_username = User.query.filter_by(username=username).first()
        if existing_username:
            flash('Username already exists. Please choose a different username.', 'warning')
            return render_template('register.html')
            
        existing_email = User.query.filter_by(email=email).first()
        if existing_email:
            flash('Email already registered. Please use a different email or try logging in.', 'warning')
            return render_template('register.html')
        
        # Create new user with enhanced data for Supabase
        hashed_password = generate_password_hash(password)
        user = User(
            username=username, 
            password=hashed_password, 
            email=email,
            name=username,  # Default name to username
            is_confirmed=False,  # Will be confirmed via email or auto-confirmed
            role='user'  # Default role
        )
        
        try:
            db.session.add(user)
            db.session.commit()
            
            # Check if email service is configured
            if (os.getenv('SMTP_USERNAME') and os.getenv('SMTP_PASSWORD') and 
                os.getenv('SMTP_SERVER') and current_app.config.get('ENVIRONMENT') == 'production'):
                
                # Send confirmation email in production
                try:
                    token = generate_confirmation_token(user.email)
                    confirm_url = url_for('auth.confirm_email', token=token, _external=True)
                    
                    email_body = f"""
Welcome to Youth Times!

Hi {username},

Thank you for registering with Youth Times! Please click the following link to confirm your email address and activate your account:

{confirm_url}

This confirmation link will expire in 1 hour for security reasons.

Once confirmed, you'll be able to:
• Submit articles for publication
• Comment on articles  
• Receive notifications about your submissions
• Access your personalized dashboard

If you didn't create this account, please ignore this email.

Welcome to the Youth Times community!

Best regards,
The Youth Times Team
                    """
                    
                    if send_email(user.email, 'Welcome to Youth Times - Confirm Your Account', email_body):
                        flash('Registration successful! Please check your email to confirm your account before logging in.', 'success')
                    else:
                        # Email failed, but auto-confirm user
                        user.is_confirmed = True
                        db.session.commit()
                        flash('Registration successful! Email confirmation failed, but your account has been activated.', 'warning')
                        
                except Exception as e:
                    # Email failed, auto-confirm for better user experience
                    user.is_confirmed = True
                    db.session.commit()
                    flash('Registration successful! Email service unavailable, but your account has been activated.', 'success')
            else:
                # Auto-confirm if email not configured (development mode) or no email service
                user.is_confirmed = True
                db.session.commit()
                flash('Registration successful! You can now log in.', 'success')
            
            # Log successful registration
            logging.info(f"New user registered: {username} (email: {email})")
            return redirect(url_for('auth.login'))
            
        except IntegrityError as e:
            db.session.rollback()
            logging.error(f"Registration failed due to database constraint: {str(e)}")
            flash('Registration failed due to a database error. Username or email might already exist.', 'danger')
            return render_template('register.html')
        except Exception as e:
            db.session.rollback()
            logging.error(f"Registration failed: {str(e)}")
            flash('An unexpected error occurred during registration. Please try again.', 'danger')
            return render_template('register.html')
    
    return render_template('register.html')

@bp.route('/resend_confirmation')
def resend_confirmation():
    """Resend email confirmation for unconfirmed users"""
    username_or_email = request.args.get('username', '').strip()
    
    if not username_or_email:
        flash('Please provide your username or email address.', 'warning')
        return redirect(url_for('auth.login'))
    
    # Find user by username or email
    user = None
    if '@' in username_or_email:
        user = User.query.filter_by(email=username_or_email).first()
    else:
        user = User.query.filter_by(username=username_or_email).first()
    
    if not user:
        flash('User not found. Please check your username or email.', 'danger')
        return redirect(url_for('auth.login'))
    
    if user.is_confirmed:
        flash('Your account is already confirmed. You can log in now.', 'info')
        return redirect(url_for('auth.login'))
    
    # Check if email service is configured
    if not (os.getenv('SMTP_USERNAME') and os.getenv('SMTP_PASSWORD')):
        # Auto-confirm if email service not available
        user.is_confirmed = True
        db.session.commit()
        flash('Email service not configured. Your account has been automatically confirmed.', 'success')
        return redirect(url_for('auth.login'))
    
    try:
        # Send confirmation email
        token = generate_confirmation_token(user.email)
        confirm_url = url_for('auth.confirm_email', token=token, _external=True)
        
        email_body = f"""
Hi {user.name or user.username},

You requested a new confirmation email for your Youth Times account.

Please click the following link to confirm your email address:
{confirm_url}

This link will expire in 1 hour for security reasons.

If you didn't request this email, you can safely ignore it.

Best regards,
The Youth Times Team
        """
        
        if send_email(user.email, 'Youth Times - Confirm Your Account', email_body):
            flash(f'Confirmation email sent to {user.email}. Please check your inbox.', 'success')
        else:
            # Auto-confirm if email fails
            user.is_confirmed = True
            db.session.commit()
            flash('Email sending failed, but your account has been automatically confirmed.', 'warning')
            
    except Exception as e:
        logging.error(f"Resend confirmation failed: {str(e)}")
        flash('Unable to send confirmation email. Please try again later.', 'danger')
    
    return redirect(url_for('auth.login'))

@bp.route('/confirm/<token>')
def confirm_email(token):
    """Confirm email address with token"""
    email = confirm_token(token)
    if not email:
        flash('The confirmation link is invalid or has expired. Please request a new one.', 'danger')
        return redirect(url_for('auth.login'))
    
    user = User.query.filter_by(email=email).first()
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('auth.login'))
    
    if user.is_confirmed:
        flash('Your account is already confirmed. Please log in.', 'info')
        return redirect(url_for('auth.login'))
    
    try:
        # Confirm the user
        user.is_confirmed = True
        db.session.commit()
        
        logging.info(f"Email confirmed for user: {user.username} ({user.email})")
        flash('Congratulations! Your email has been confirmed. You can now log in.', 'success')
        return render_template('email_confirmed.html', user=user)
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Email confirmation failed: {str(e)}")
        flash('An error occurred during confirmation. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

# Google OAuth routes
@bp.route('/login/google')
def google_login():
    """Initiate Google OAuth login with environment-aware redirect URI"""
    try:
        # Check if Google OAuth is configured
        if not hasattr(oauth, 'google'):
            flash('Google login is not configured. Please contact the administrator.', 'danger')
            return redirect(url_for('auth.login'))
        
        # Build redirect URI based on environment
        if current_app.config.get('ENVIRONMENT') == 'production':
            # For production, use the configured production URL
            base_url = os.getenv('PRODUCTION_URL', request.host_url.rstrip('/'))
            redirect_uri = f"{base_url}/auth/google/callback"
        else:
            # For development, use request context
            redirect_uri = url_for('auth.google_callback', _external=True)
        
        return oauth.google.authorize_redirect(redirect_uri)
        
    except Exception as e:
        print(f"Google OAuth initiation error: {str(e)}")
        flash('Google login is temporarily unavailable. Please try regular login or contact support.', 'danger')
        return redirect(url_for('auth.login'))

@bp.route('/auth/google/callback')
def google_callback():
    """Handle Google OAuth callback with enhanced Supabase integration"""
    try:
        # Get the access token from Google
        token = oauth.google.authorize_access_token()
        
        # Get user info from the token
        user_info = token.get('userinfo')
        if not user_info:
            # Try alternative method to get user info
            try:
                resp = oauth.google.parse_id_token(token)
                user_info = resp
            except Exception:
                pass
        
        if not user_info:
            flash('Unable to retrieve your information from Google. Please try again or use regular login.', 'danger')
            return redirect(url_for('auth.login'))
        
        email = user_info.get('email')
        google_id = user_info.get('sub')  # Google user ID
        
        if not email:
            flash('Your Google account must have an email address to continue.', 'danger')
            return redirect(url_for('auth.login'))
        
        # Check if user exists by email (primary check)
        user = User.query.filter_by(email=email).first()
        
        if not user:
            # Create new user with Google account info
            username = email.split('@')[0]
            
            # Ensure username is unique in Supabase
            counter = 1
            original_username = username
            while User.query.filter_by(username=username).first():
                username = f"{original_username}{counter}"
                counter += 1
            
            # Create new user with comprehensive Google data
            user = User(
                username=username,
                email=email,
                name=user_info.get('name', email.split('@')[0]),
                profile_image=user_info.get('picture', ''),
                password=generate_password_hash(os.urandom(32).hex()),  # Secure random password
                is_confirmed=True,  # Google accounts are pre-verified
                role='user'  # Default role for new users
            )
            
            try:
                db.session.add(user)
                db.session.commit()
                flash(f'Welcome to Youth Times, {user.name}! Your account has been created with Google.', 'success')
            except Exception as e:
                db.session.rollback()
                logging.error(f"Failed to create Google user: {str(e)}")
                flash('Unable to create your account. Please try again or contact support.', 'danger')
                return redirect(url_for('auth.login'))
        else:
            # Update existing user with latest Google info
            try:
                # Update profile with fresh Google data
                if user_info.get('name'):
                    user.name = user_info.get('name')
                if user_info.get('picture'):
                    user.profile_image = user_info.get('picture')
                
                # Ensure Google users are always confirmed
                user.is_confirmed = True
                
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                logging.error(f"Failed to update Google user: {str(e)}")
                # Continue with login even if update fails
        
        # Log the user in with session persistence
        login_user(user, remember=True)
        
        # Success message with personalized greeting
        greeting_name = user.name or user.username
        flash(f'Welcome back, {greeting_name}! Successfully logged in with Google.', 'success')
        
        # Log successful Google login
        logging.info(f"Google OAuth login successful for user: {user.username} (email: {user.email})")
        
        # Redirect based on user role and next parameter
        next_page = request.args.get('next')
        if next_page and next_page.startswith('/'):
            return redirect(next_page)
        
        if user.role == 'admin':
            return redirect(url_for('admin.admin_panel'))
        return redirect(url_for('articles.home'))
        
    except Exception as e:
        # Enhanced error logging for debugging
        import traceback
        error_details = traceback.format_exc()
        logging.error(f"Google OAuth Error: {str(e)}\n{error_details}")
        
        # User-friendly error message
        flash('Google authentication encountered an issue. Please try again or use regular login.', 'danger')
        return redirect(url_for('auth.login'))

@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username_or_email = request.form['username'].strip()
        password = request.form['password']
        
        # Try to find user by username or email
        user = None
        
        # Check if input is an email (contains @)
        if '@' in username_or_email:
            user = User.query.filter_by(email=username_or_email).first()
        else:
            user = User.query.filter_by(username=username_or_email).first()
        
        # If not found by the first method, try the other
        if not user:
            if '@' in username_or_email:
                # Tried email, now try as username
                user = User.query.filter_by(username=username_or_email).first()
            else:
                # Tried username, now try as email
                user = User.query.filter_by(email=username_or_email).first()
        
        if user and check_password_hash(user.password, password):
            # Check if email is confirmed (skip for admin and Google users)
            if not user.is_confirmed and user.role != 'admin':
                flash('Please confirm your email address before logging in. Check your email for the confirmation link.', 'warning')
                return render_template('login.html')
            
            login_user(user, remember=True)  # Remember user session
            logging.info(f"User '{user.username}' (email: {user.email}) logged in successfully; role: {user.role}")
            
            # Handle 'next' parameter for protected routes
            next_page = request.args.get('next')
            if next_page and next_page.startswith('/'):
                return redirect(next_page)
            
            # Success message with user's name
            flash(f'Welcome back, {user.name or user.username}!', 'success')
            
            # Default redirects based on role
            if user.role == 'admin':
                return redirect(url_for('admin.admin_panel'))
            return redirect(url_for('articles.home'))
        else:
            flash("Invalid username/email or password. Please try again.", 'danger')
    
    return render_template('login.html')

# Supabase Google OAuth routes
@bp.route('/login/google/supabase')
def google_login_supabase():
    """Initiate Google OAuth login through Supabase"""
    try:
        # Get redirect parameter
        redirect_to = request.args.get('next', url_for('articles.home'))
        
        # Get Google OAuth URL from Supabase
        oauth_url = supabase_auth.get_google_oauth_url(redirect_to)
        
        if oauth_url:
            return redirect(oauth_url)
        else:
            flash('Google login through Supabase is not configured properly.', 'danger')
            return redirect(url_for('auth.login'))
            
    except Exception as e:
        logging.error(f"Supabase Google OAuth initiation error: {str(e)}")
        flash('Google login is temporarily unavailable. Please try regular login.', 'danger')
        return redirect(url_for('auth.login'))

@bp.route('/auth/supabase/callback')
def supabase_oauth_callback():
    """Handle Supabase OAuth callback"""
    try:
        # Get tokens from URL parameters (Supabase redirects with these)
        access_token = request.args.get('access_token')
        refresh_token = request.args.get('refresh_token')
        redirect_to = request.args.get('redirect_to', url_for('articles.home'))
        
        if not access_token or not refresh_token:
            flash('Authentication failed. Missing tokens from Supabase.', 'danger')
            return redirect(url_for('auth.login'))
        
        # Handle OAuth callback through Supabase
        user_data = supabase_auth.handle_oauth_callback(access_token, refresh_token)
        
        if not user_data:
            flash('Failed to get user information from Supabase.', 'danger')
            return redirect(url_for('auth.login'))
        
        email = user_data.get('email')
        supabase_user_id = user_data.get('id')
        
        if not email:
            flash('Email not provided by Google through Supabase.', 'danger')
            return redirect(url_for('auth.login'))
        
        # Check if user exists by email
        user = User.query.filter_by(email=email).first()
        
        if not user:
            # Create new user with Supabase Google data
            username = email.split('@')[0]
            
            # Ensure username is unique
            counter = 1
            original_username = username
            while User.query.filter_by(username=username).first():
                username = f"{original_username}{counter}"
                counter += 1
            
            user = User(
                username=username,
                email=email,
                name=user_data.get('name', username),
                profile_image=user_data.get('picture', ''),
                password=generate_password_hash(os.urandom(32).hex()),
                is_confirmed=True,  # Supabase Google users are pre-verified
                role='user'
            )
            
            try:
                db.session.add(user)
                db.session.commit()
                flash(f'Welcome to Youth Times, {user.name}! Account created with Google via Supabase.', 'success')
            except Exception as e:
                db.session.rollback()
                logging.error(f"Failed to create Supabase user: {str(e)}")
                flash('Unable to create your account. Please try again.', 'danger')
                return redirect(url_for('auth.login'))
        else:
            # Update existing user with Supabase Google data
            try:
                if user_data.get('name'):
                    user.name = user_data.get('name')
                if user_data.get('picture'):
                    user.profile_image = user_data.get('picture')
                user.is_confirmed = True
                db.session.commit()
            except Exception as e:
                db.session.rollback()
                logging.error(f"Failed to update Supabase user: {str(e)}")
        
        # Store Supabase user ID in session for future API calls
        session['supabase_user_id'] = supabase_user_id
        session['supabase_access_token'] = access_token
        
        # Log the user in
        login_user(user, remember=True)
        flash(f'Welcome back, {user.name or user.username}! Logged in via Supabase.', 'success')
        
        logging.info(f"Supabase Google OAuth login successful for user: {user.username} (email: {user.email})")
        
        # Redirect to intended page or default
        if redirect_to and redirect_to.startswith('/'):
            return redirect(redirect_to)
        
        if user.role == 'admin':
            return redirect(url_for('admin.admin_panel'))
        return redirect(url_for('articles.home'))
        
    except Exception as e:
        logging.error(f"Supabase OAuth callback error: {str(e)}")
        flash('Authentication failed. Please try again.', 'danger')
        return redirect(url_for('auth.login'))

@bp.route('/logout')
@login_required
def logout():
    # Sign out from Supabase if logged in via Supabase
    if 'supabase_user_id' in session:
        supabase_auth.sign_out()
        session.pop('supabase_user_id', None)
        session.pop('supabase_access_token', None)
    
    logout_user()
    flash('You have been logged out successfully.', 'success')
    return redirect(url_for('auth.login'))

@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST' and 'update_profile' in request.form:
        current_user.name = request.form.get('name')
        current_user.bio = request.form.get('bio')
        current_user.email = request.form.get('email')
        current_user.profile_image = request.form.get('profile_image')
        current_user.location = request.form.get('location')
        current_user.website = request.form.get('website')
        current_user.gender = request.form.get('gender')
        
        # Handle Date of Birth
        dob_str = request.form.get('date_of_birth')
        if dob_str:
            from datetime import datetime
            try:
                current_user.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Invalid date format.', 'danger')
                return redirect(url_for('auth.profile'))
        else:
            current_user.date_of_birth = None
        
        # Handle file upload (if implemented)
        # For now, we'll use the profile_image URL field
        
        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('auth.profile'))
    # GET or no profile update, show profile
    user = current_user
    articles = Article.query.filter_by(submitted_by=user.id).order_by(Article.id.desc()).all()
    return render_template('profile.html', user=user, articles=articles)

@bp.route('/change_password', methods=['POST'])
@login_required
def change_password():
    old = request.form.get('old_password')
    new = request.form.get('new_password')
    confirm = request.form.get('confirm_password')
    if not check_password_hash(current_user.password, old):
        flash('Current password is incorrect.', 'danger')
    elif new != confirm:
        flash('New passwords do not match.', 'danger')
    else:
        current_user.password = generate_password_hash(new)
        db.session.commit()
        # send email notification
        if current_user.email:
            send_email(current_user.email, 'Your password has changed',
                       'Your password was changed successfully.')
        flash('Password changed successfully.', 'success')
    return redirect(url_for('auth.profile'))

@bp.route('/test-email')
def test_email():
    """Test route to verify email configuration"""
    if not current_user.is_authenticated or current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('auth.login'))
    
    test_email_addr = os.getenv('SMTP_USERNAME')
    if not test_email_addr:
        flash('Email not configured.', 'warning')
        return redirect(url_for('admin.admin_panel'))
    
    subject = 'Test Email - Youth Times'
    body = '''
    This is a test email from your Youth Times application.
    
    If you receive this email, your SMTP configuration is working correctly!
    
    Sent at: ''' + str(db.func.now())
    
    if send_email(test_email_addr, subject, body):
        flash(f'Test email sent successfully to {test_email_addr}!', 'success')
    else:
        flash('Failed to send test email. Check your SMTP configuration.', 'danger')
    
    return redirect(url_for('admin.admin_panel'))
