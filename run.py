from app import create_app
from app.models import User
from app import db
from werkzeug.security import generate_password_hash
import os

# Create app instance for WSGI servers (Gunicorn, etc.)
app = create_app()

def test_database_connection():
    """Test database connection before starting the application"""
    try:
        with app.app_context():
            db.session.execute(db.text('SELECT 1'))
        return True
    except Exception as e:
        print(f"\n❌ DATABASE CONNECTION FAILED")
        print(f"Error: {str(e)}")
        print()
        if app.config.get('ENVIRONMENT') == 'production':
            print("🔗 Supabase/PostgreSQL connection issues:")
            print("   • Check your DATABASE_URL environment variable")
            print("   • Verify Supabase project is active")
            print("   • Ensure database credentials are correct")
            print("   • Check network connectivity to Supabase")
        else:
            print("📁 SQLite connection issues:")
            print("   • Check if 'instance' directory exists")
            print("   • Verify write permissions")
        print("="*60)
        return False

def setup_admin_from_env():
    """Setup admin user from environment variables or exit with error if not provided"""
    try:
        with app.app_context():
            # Check if any super admin exists
            existing_super_admin = User.query.filter_by(is_super_admin=True).first()
            
            if not existing_super_admin:
                # Get admin credentials from environment variables
                admin_username = os.getenv('DEFAULT_ADMIN_USERNAME')
                admin_password = os.getenv('DEFAULT_ADMIN_PASSWORD')
                admin_email = os.getenv('DEFAULT_ADMIN_EMAIL')
                admin_name = os.getenv('DEFAULT_ADMIN_NAME')
                
                # Check if required credentials are provided
                if not admin_username or not admin_password:
                    print("\n" + "="*60)
                    print("❌ ERROR: ADMIN CREDENTIALS NOT FOUND")
                    print("="*60)
                    print("🚨 Cannot start application without admin credentials!")
                    print()
                    print("📝 Please setup admin credentials in your environment:")
                    print("   DEFAULT_ADMIN_USERNAME=your_admin_username")
                    print("   DEFAULT_ADMIN_PASSWORD=your_secure_password")
                    print("   DEFAULT_ADMIN_EMAIL=admin@yoursite.com")
                    print("   DEFAULT_ADMIN_NAME=Administrator")
                    print()
                    print("💡 Set these as environment variables in Render dashboard")
                    print("="*60)
                    return False
                
                # Create super admin user
                super_admin = User(
                    username=admin_username,
                    password=generate_password_hash(admin_password),
                    role='admin',
                    is_super_admin=True,
                    is_confirmed=True,
                    name=admin_name or 'Administrator',
                    email=admin_email
                )
                
                db.session.add(super_admin)
                db.session.commit()
                print(f"✅ Admin user '{admin_username}' created successfully")
                return True
    except Exception as e:
        # Handle any errors (user might already exist, etc.)
        db.session.rollback()
        if 'already exists' in str(e).lower() or 'duplicate' in str(e).lower():
            print(f"ℹ️  Admin user already exists: {str(e)}")
            return True
        else:
            print(f"❌ Error setting up admin user: {str(e)}")
            return False
    
    return True

if __name__ == '__main__':
    # Test database connection first
    if not test_database_connection():
        print("💥 Cannot start application without database connection")
        exit(1)
    
    # Setup admin from environment variables
    if not setup_admin_from_env():
        print("⚠️  Warning: Could not setup admin user, but continuing anyway...")
    
    # Get server configuration from environment
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'True').lower() in ('true', '1', 'yes')

    print("\n🚀 Starting Youth Times Project...")
    print(f"📍 Access your application at: http://{host}:{port}")
    print(f"🔧 Admin Panel: http://{host}:{port}/admin")
    
    # Show database info
    db_type = "PostgreSQL/Supabase" if app.config.get('ENVIRONMENT') == 'production' else "SQLite"
    print(f"🗄️  Database: {db_type}")
    print("-"*60)

    app.run(host=host, port=port, debug=debug)
