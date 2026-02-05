from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from werkzeug.security import generate_password_hash
from config import Config
from sqlalchemy import inspect, text
import click
import os
from flask import url_for
from authlib.integrations.flask_client import OAuth

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
oauth = OAuth()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Force HTTPS for url_for(_external=True)
    app.config['PREFERRED_URL_SCHEME'] = 'https'
    # Ensure Flask recognizes HTTPS when behind a proxy (Render)
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    # Redirect all HTTP requests to HTTPS in production
    from flask import request, redirect
    @app.before_request
    def force_https():
        if not request.is_secure and app.config.get('ENVIRONMENT') == 'production':
            url = request.url.replace('http://', 'https://', 1)
            return redirect(url, code=301)

    # Initialize Authlib OAuth
    oauth.init_app(app)
    
    # Register Google OAuth client with comprehensive configuration
    if app.config.get('GOOGLE_CLIENT_ID') and app.config.get('GOOGLE_CLIENT_SECRET'):
        # Determine redirect URI based on environment
        if app.config.get('ENVIRONMENT') == 'production':
            # For production (Render/Supabase), use HTTPS
            base_url = os.getenv('PRODUCTION_URL', 'https://youth-times.onrender.com')
        else:
            # For development
            base_url = f"http://localhost:{app.config.get('PORT', 5000)}"
        
        oauth.register(
            name='google',
            client_id=app.config['GOOGLE_CLIENT_ID'],
            client_secret=app.config['GOOGLE_CLIENT_SECRET'],
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_kwargs={
                'scope': 'openid email profile',
                'prompt': 'select_account'  # Allow users to select Google account
            }
        )
        print(f"✅ Google OAuth configured for: {base_url}")
    else:
        print("⚠️  Google OAuth not configured (missing credentials)")

    db.init_app(app)
    login_manager.init_app(app)

    # Register nl2br filter for Jinja2
    def nl2br(value):
        if value is None:
            return ''
        return value.replace('\n', '<br>')
    
    # Register excerpt filter for creating text excerpts from HTML
    def excerpt(value, length=200):
        import bleach
        try:
            # Remove HTML tags to get plain text
            text = bleach.clean(value, tags=[], strip=True)
            # Clean up extra whitespace
            text = ' '.join(text.split())
            # Truncate if needed
            if len(text) > length:
                text = text[:length].rsplit(' ', 1)[0] + '...'
            return text
        except Exception:
            return value[:length] + '...' if len(value) > length else value
    
    app.jinja_env.filters['nl2br'] = nl2br
    app.jinja_env.filters['excerpt'] = excerpt

    from . import models

    from .routes.articles import bp as articles_bp
    app.register_blueprint(articles_bp)
    
    from .routes.auth import bp as auth_bp
    app.register_blueprint(auth_bp)
    
    from .routes.admin import bp as admin_bp
    app.register_blueprint(admin_bp)
    
    from .routes.weather import bp as weather_bp
    app.register_blueprint(weather_bp)

    @login_manager.user_loader
    def load_user(user_id):
        from .models import User
        return User.query.get(int(user_id))

    # Database initialization
    def init_database():
        """Initialize database with proper schema for both SQLite and PostgreSQL"""
        try:
            # Create all tables
            db.create_all()
            
            # Handle database-specific setup
            if app.config.get('ENVIRONMENT') == 'production':
                # PostgreSQL/Supabase specific setup
                init_postgresql_database()
            else:
                # SQLite specific setup for development
                init_sqlite_database()
                
            # Create default data
            create_default_categories()
            
        except Exception as e:
            print(f"⚠️  Database initialization warning: {str(e)}")
            print("💡 The application will continue, but some features may not work properly")
            # In production, we don't exit; we let the app continue to handle the error gracefully
            if app.config.get('ENVIRONMENT') != 'production':
                print("🔗 Verify your database connection and credentials")
                # Only exit in development, not production (where Render manages startup)
    
    def init_postgresql_database():
        """PostgreSQL/Supabase specific initialization"""
        # For PostgreSQL, we rely on the models to define the schema
        # No need for manual ALTER TABLE statements as they cause issues
        pass
    
    def init_sqlite_database():
        """SQLite specific initialization with migration support"""
        try:
            inspector = inspect(db.engine)
            
            # Check and add missing columns for existing SQLite databases
            # This is only needed for SQLite migration support
            
            # Article table migrations
            if 'article' in inspector.get_table_names():
                article_cols = [col['name'] for col in inspector.get_columns('article')]
                
                if 'trust_score' not in article_cols:
                    db.session.execute(text('ALTER TABLE article ADD COLUMN trust_score FLOAT'))
                if 'category_id' not in article_cols:
                    db.session.execute(text('ALTER TABLE article ADD COLUMN category_id INTEGER'))
                if 'tags' not in article_cols:
                    db.session.execute(text('ALTER TABLE article ADD COLUMN tags VARCHAR(500)'))
                if 'image_url' not in article_cols:
                    db.session.execute(text('ALTER TABLE article ADD COLUMN image_url VARCHAR(500)'))
                if 'created_at' not in article_cols:
                    db.session.execute(text('ALTER TABLE article ADD COLUMN created_at DATETIME'))
                    db.session.execute(text("UPDATE article SET created_at = datetime('now') WHERE created_at IS NULL"))
            
            # User table migrations
            if 'user' in inspector.get_table_names():
                user_cols = [col['name'] for col in inspector.get_columns('user')]
                
                if 'name' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN name VARCHAR(150)'))
                if 'bio' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN bio TEXT'))
                if 'email' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN email VARCHAR(150)'))
                if 'profile_image' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN profile_image VARCHAR(200)'))
                if 'is_confirmed' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN is_confirmed BOOLEAN DEFAULT 0'))
                if 'is_super_admin' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN is_super_admin BOOLEAN DEFAULT 0'))
                if 'date_of_birth' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN date_of_birth DATE'))
                if 'gender' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN gender VARCHAR(20)'))
                if 'location' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN location VARCHAR(100)'))
                if 'website' not in user_cols:
                    db.session.execute(text('ALTER TABLE user ADD COLUMN website VARCHAR(200)'))
            
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            print(f"⚠️  SQLite migration warning: {str(e)}")
    
    def create_default_categories():
        """Create default categories if they don't exist"""
        try:
            from .models import Category
            
            default_categories = [
                {'name': 'News', 'description': 'Latest campus and world news', 'color': '#EF4444'},
                {'name': 'Sports', 'description': 'Sports coverage and updates', 'color': '#10B981'},
                {'name': 'Opinion', 'description': 'Editorial and opinion pieces', 'color': '#8B5CF6'},
                {'name': 'Arts & Culture', 'description': 'Arts, culture, and entertainment', 'color': '#F59E0B'},
                {'name': 'Technology', 'description': 'Tech news and innovations', 'color': '#3B82F6'},
                {'name': 'Lifestyle', 'description': 'Lifestyle and student life', 'color': '#EC4899'}
            ]
            
            for cat_data in default_categories:
                if not Category.query.filter_by(name=cat_data['name']).first():
                    category = Category(**cat_data)
                    db.session.add(category)
            
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            print(f"⚠️  Failed to create default categories: {str(e)}")
    
    # Initialize database with app context
    with app.app_context():
        init_database()

        # Optionally: Seed or update default admin user from environment variables (for public repos, do not hardcode)
        # from .models import User
        # import os
        # admin_username = os.getenv('ADMIN_USERNAME')
        # admin_password = os.getenv('ADMIN_PASSWORD')
        # if admin_username and admin_password:
        #     existing_admin = User.query.filter_by(username=admin_username).first()
        #     if existing_admin:
        #         existing_admin.role = 'admin'
        #         existing_admin.password = generate_password_hash(admin_password)
        #         existing_admin.is_confirmed = True
        #     else:
        #         admin = User(
        #             username=admin_username,
        #             password=generate_password_hash(admin_password),
        #             role='admin',
        #             is_confirmed=True
        #         )
        #         db.session.add(admin)
        #     db.session.commit()

    # CLI command: create admin user
    @app.cli.command('create-admin')
    @click.option('--username', prompt='Admin username', default=lambda: os.getenv('DEFAULT_ADMIN_USERNAME', 'admin'), help='Username for admin user')
    @click.option('--password', prompt='Admin password', hide_input=True, confirmation_prompt=True, default=lambda: os.getenv('DEFAULT_ADMIN_PASSWORD', 'admin123'), help='Password for admin user')
    @click.option('--email', default=lambda: os.getenv('DEFAULT_ADMIN_EMAIL'), help='Email for admin user')
    @click.option('--name', default=lambda: os.getenv('DEFAULT_ADMIN_NAME', 'Administrator'), help='Display name for admin user')
    @click.option('--super-admin', is_flag=True, default=True, help='Make this a super admin (cannot be demoted)')
    def create_admin(username, password, email, name, super_admin):
        """Create an admin user"""
        from .models import User
        
        # Check if user already exists
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            existing_user.role = 'admin'
            existing_user.password = generate_password_hash(password)
            existing_user.is_confirmed = True
            existing_user.is_super_admin = super_admin
            if email:
                existing_user.email = email
            if name:
                existing_user.name = name
            if super_admin:
                click.echo(f'Updated existing user "{username}" to super admin.')
            else:
                click.echo(f'Updated existing user "{username}" to admin.')
        else:
            admin = User(
                username=username,
                password=generate_password_hash(password),
                role='admin',
                is_confirmed=True,
                is_super_admin=super_admin,
                email=email,
                name=name or 'Administrator'
            )
            db.session.add(admin)
            if super_admin:
                click.echo(f'Created new super admin user "{username}".')
            else:
                click.echo(f'Created new admin user "{username}".')
        
        db.session.commit()
        click.echo('Admin user ready!')

    # Error handlers
    @app.errorhandler(404)
    def not_found_error(error):
        from flask import render_template, request
        from .models import Article, Analytics
        
        # Get popular articles for 404 page
        popular_articles = Article.query.filter_by(status='approved').limit(5).all()
        
        # Log 404 error
        analytics = Analytics(event_type='404_error')
        db.session.add(analytics)
        db.session.commit()
        
        return render_template('404.html', articles=popular_articles), 404

    @app.errorhandler(500)
    def internal_error(error):
        from flask import render_template, request
        from .models import Article, Analytics
        
        db.session.rollback()
        
        # Get popular articles for 500 page
        popular_articles = Article.query.filter_by(status='approved').limit(5).all()
        
        # Log 500 error
        analytics = Analytics(event_type='500_error')
        db.session.add(analytics)
        db.session.commit()
        
        return render_template('500.html', articles=popular_articles), 500

    # CLI command: send digest of approved articles
    @app.cli.command('send-digest')
    def send_digest():
        """Prints a digest of all approved articles with links"""
        from .models import Article
        arts = Article.query.filter_by(status='approved').order_by(Article.id.desc()).all()
        if not arts:
            click.echo('No approved articles found.')
            return
        click.echo('Approved Articles Digest:')
        for art in arts:
            link = url_for('articles.view_article', id=art.id, _external=True)
            click.echo(f"- {art.title}: {link}")

    # Add context processor for footer statistics
    @app.context_processor
    def inject_footer_stats():
        """Inject footer statistics into all templates"""
        try:
            from .models import Article, User
            total_articles = Article.query.filter_by(status='approved').count()
            total_users = User.query.count()
            return {
                'total_articles': total_articles,
                'total_users': total_users
            }
        except Exception:
            # Return default values if database is not available
            return {
                'total_articles': 0,
                'total_users': 0
            }

    return app