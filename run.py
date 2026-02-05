from app import create_app
from app.models import User
from app import db
from werkzeug.security import generate_password_hash
import os

app = create_app()

def test_database_connection():
    """Test database connection before starting the application"""
    with app.app_context():
        try:
            # Test database connection
            db.session.execute(db.text('SELECT 1'))
            return True
        except Exception as e:
            print(f"\\n❌ DATABASE CONNECTION FAILED")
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
                print("📝 Please setup admin credentials in your .env file:")
                print("   DEFAULT_ADMIN_USERNAME=your_admin_username")
                print("   DEFAULT_ADMIN_PASSWORD=your_secure_password")
                print("   DEFAULT_ADMIN_EMAIL=admin@yoursite.com")
                print("   DEFAULT_ADMIN_NAME=Administrator")
                print()
                print("💡 Copy .env.example to .env and update the values")
                print("="*60)
                exit(1)  # Exit with error code
            
            try:
                # Create super admin user silently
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
            except Exception as e:
                # Handle any errors (user might already exist, etc.)
                db.session.rollback()
                print(f"\n❌ ERROR: Failed to create admin user: {str(e)}")
                print("💡 Admin user might already exist or database error occurred")
                exit(1)

if __name__ == '__main__':
    # Test database connection first
    if not test_database_connection():
        print("💥 Cannot start application without database connection")
        exit(1)
    
    # Setup admin from environment variables
    setup_admin_from_env()
    
    # Get server configuration from environment
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'True').lower() in ('true', '1', 'yes')

    print("\\n🚀 Starting Youth Times Project...")
    print(f"📍 Access your application at: http://{host}:{port}")
    print(f"🔧 Admin Panel: http://{host}:{port}/admin")
    
    # Show database info
    db_type = "PostgreSQL/Supabase" if app.config.get('ENVIRONMENT') == 'production' else "SQLite"
    print(f"🗄️  Database: {db_type}")
    print("-"*60)

    app.run(host=host, port=port, debug=debug)
