import os
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Determine environment: 'local' or 'production'
    ENVIRONMENT = os.getenv("FLASK_ENV", "local")

    if ENVIRONMENT == "production":
        # For Render/Supabase PostgreSQL
        SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
        
        if not SQLALCHEMY_DATABASE_URI:
            # Fallback to constructed URL if DATABASE_URL not provided
            SQLALCHEMY_DATABASE_URI = "postgresql://postgres.pvbmagvkqslxqsjhniga:YouthTimes2025@aws-1-ap-south-1.pooler.supabase.com:6543/postgres"
        
        # Convert postgres:// to postgresql:// for SQLAlchemy compatibility
        if SQLALCHEMY_DATABASE_URI and SQLALCHEMY_DATABASE_URI.startswith("postgres://"):
            SQLALCHEMY_DATABASE_URI = SQLALCHEMY_DATABASE_URI.replace("postgres://", "postgresql://")
    else:
        # Local development with SQLite
        SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(basedir, 'instance', 'local.db')

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # PostgreSQL/Supabase specific configuration
    if ENVIRONMENT == "production":
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,  # Verify connections before use
            'pool_recycle': 300,    # Recycle connections every 5 minutes
            'pool_timeout': 20,     # Connection timeout
            'max_overflow': 0,      # Don't allow overflow connections
        }

    # Use secret key from environment or fallback for dev
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")

    # Google OAuth
    GOOGLE_CLIENT_ID = os.getenv('GOOGLE_CLIENT_ID')
    GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET')
    
    # Production URL for OAuth redirects (Render/Supabase deployment)
    PRODUCTION_URL = os.getenv('PRODUCTION_URL', 'https://youth-times.onrender.com')
    
    # Supabase Configuration
    SUPABASE_URL = os.getenv('SUPABASE_URL', 'https://hjnwkaqmfkkwyxgjfsin.supabase.co')
    SUPABASE_ANON_KEY = os.getenv('SUPABASE_ANON_KEY')
    SUPABASE_SERVICE_ROLE_KEY = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
    
    # For email confirmation
    SECURITY_PASSWORD_SALT = os.getenv('SECURITY_PASSWORD_SALT', 'dev-salt')
    
    # OpenWeather API
    OPENWEATHER_API_KEY = os.getenv('OPENWEATHER_API_KEY')
    
    # Cloudinary for image uploads
    CLOUDINARY_URL = os.getenv('CLOUDINARY_URL')
    
    # Email Configuration
    SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.getenv('SMTP_PORT', 587))
    SMTP_USERNAME = os.getenv('SMTP_USERNAME')
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD')
    EMAIL_SENDER = os.getenv('EMAIL_SENDER', 'noreply@youthtimes.com')
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'True').lower() in ('true', '1', 'yes')
    
    # Redis Configuration (if needed for caching/sessions)
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')
    
    # Server Configuration
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PORT', 5000))
    DEBUG = os.getenv('DEBUG', 'True').lower() in ('true', '1', 'yes')
    TESTING = os.getenv('TESTING', 'False').lower() in ('true', '1', 'yes')
    
    # Default Admin Configuration
    DEFAULT_ADMIN_USERNAME = os.getenv('DEFAULT_ADMIN_USERNAME', 'admin')
    DEFAULT_ADMIN_PASSWORD = os.getenv('DEFAULT_ADMIN_PASSWORD', 'admin123')
    DEFAULT_ADMIN_EMAIL = os.getenv('DEFAULT_ADMIN_EMAIL', 'admin@youthtimes.com')
    DEFAULT_ADMIN_NAME = os.getenv('DEFAULT_ADMIN_NAME', 'System Administrator')
