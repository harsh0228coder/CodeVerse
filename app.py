from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
import psycopg2
from psycopg2.extras import RealDictCursor
import bcrypt
import re
import os
from functools import wraps
import secrets
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
import random

load_dotenv()

# File upload configuration
UPLOAD_FOLDER = os.path.join('static', 'uploads', 'profile_images')
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

# Create upload directory if it doesn't exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__, template_folder='templates', static_folder='static')
app.secret_key = os.getenv('SECRET_KEY', secrets.token_hex(16))
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Database setup
DATABASE = 'users.db'
DATABASE_URL = os.getenv('DATABASE_URL')

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db_connection():
    """Create database connection - PostgreSQL for production, SQLite for local"""
    if DATABASE_URL:
        conn = psycopg2.connect(DATABASE_URL)
        conn.cursor_factory = RealDictCursor
        return conn
    else:
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row
        return conn

def get_profile_image(profile_image, username):
    """Get profile image URL with fallback"""
    if profile_image and profile_image.strip():
        return profile_image
    return f"https://ui-avatars.com/api/?name={username}&background=random&size=150&bold=true"

def init_db():
    """Initialize the database with all tables"""
    if DATABASE_URL:
        from init_db import init_postgresql
        init_postgresql()
        return
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create users table if it doesn't exist
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        bio TEXT DEFAULT '',
        profile_image TEXT DEFAULT '',
        is_verified BOOLEAN DEFAULT 0,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
    )
    ''')
    
    # Create OTP table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS otp_codes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL,
        otp_code TEXT NOT NULL,
        expires_at TIMESTAMP NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
    )
    ''')
    
    # Create followers table (LinkedIn-style connection system - table name kept for compatibility)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS followers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        follower_id INTEGER NOT NULL,
        following_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (follower_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (following_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(follower_id, following_id)
    )
    ''')
    
    # Create posts table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        content TEXT NOT NULL,
        image_url TEXT,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create post likes table (Instagram-style like system)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS post_likes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        post_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE,
        UNIQUE(user_id, post_id)
    )
    ''')
    
    # Create comments table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS comments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        post_id INTEGER NOT NULL,
        comment_text TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE
    )
    ''')
    
    # Create notifications table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        actor_id INTEGER NOT NULL,
        notification_type TEXT NOT NULL,
        post_id INTEGER,
        is_read BOOLEAN DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE
    )
    ''')
    
    # Create conversations table (for direct messaging)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user1_id INTEGER NOT NULL,
        user2_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user1_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (user2_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(user1_id, user2_id)
    )
    ''')
    
    # Create messages table (conversation_id and group_id are both nullable - one will be set)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NULL,
        group_id INTEGER NULL,
        sender_id INTEGER NOT NULL,
        message_text TEXT NOT NULL,
        is_read BOOLEAN DEFAULT 0,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE,
        FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
        FOREIGN KEY (sender_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create group_message_reads table to track which users have read which group messages
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS group_message_reads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        read_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (message_id) REFERENCES messages (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(message_id, user_id)
    )
    ''')
    
    # Create groups table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        created_by INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create group_members table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS group_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        is_admin BOOLEAN DEFAULT 0,
        joined_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(group_id, user_id)
    )
    ''')
    
    # Migration: Add full_name column to users table if it doesn't exist
    try:
        cursor.execute("SELECT full_name FROM users LIMIT 1")
    except sqlite3.OperationalError:
        cursor.execute("ALTER TABLE users ADD COLUMN full_name TEXT DEFAULT ''")
    
    # Migration: Add is_verified column to users table if it doesn't exist
    try:
        cursor.execute("SELECT is_verified FROM users LIMIT 1")
    except sqlite3.OperationalError:
        cursor.execute("ALTER TABLE users ADD COLUMN is_verified BOOLEAN DEFAULT 0")
    
    # Create admins table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
    )
    ''')
    
    # Create default admin if not exists
    cursor.execute('SELECT COUNT(*) as count FROM admins')
    if cursor.fetchone()['count'] == 0:
        default_admin_password = bcrypt.hashpw('Admin@123'.encode('utf-8'), bcrypt.gensalt())
        cursor.execute(
            'INSERT INTO admins (username, email, password_hash, full_name) VALUES (?, ?, ?, ?)',
            ('admin', 'admin@codeverse.com', default_admin_password, 'System Administrator')
        )
    
    # Migration: Fix messages table to make conversation_id nullable and add group_id
    try:
        cursor.execute("PRAGMA table_info(messages)")
        columns = cursor.fetchall()
        column_names = [col[1] for col in columns]
        
        has_group_id = 'group_id' in column_names
        
        if not has_group_id:
            cursor.execute('CREATE TEMPORARY TABLE messages_backup AS SELECT * FROM messages')
            cursor.execute('DROP TABLE messages')
            cursor.execute('''
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NULL,
                group_id INTEGER NULL,
                sender_id INTEGER NOT NULL,
                message_text TEXT NOT NULL,
                is_read BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE,
                FOREIGN KEY (group_id) REFERENCES groups (id) ON DELETE CASCADE,
                FOREIGN KEY (sender_id) REFERENCES users (id) ON DELETE CASCADE
            )
            ''')
            try:
                cursor.execute('''
                    INSERT INTO messages (id, conversation_id, sender_id, message_text, is_read, created_at)
                    SELECT id, conversation_id, sender_id, message_text, is_read, created_at
                    FROM messages_backup
                ''')
            except:
                pass
            cursor.execute('DROP TABLE IF EXISTS messages_backup')
    except sqlite3.OperationalError:
        pass
    
    # Migration: Add code-related columns to posts table if they don't exist
    try:
        cursor.execute("SELECT tags FROM posts LIMIT 1")
    except sqlite3.OperationalError:
        cursor.execute("ALTER TABLE posts ADD COLUMN tags TEXT")
    
    try:
        cursor.execute("SELECT code FROM posts LIMIT 1")
    except sqlite3.OperationalError:
        cursor.execute("ALTER TABLE posts ADD COLUMN code TEXT")
        cursor.execute("ALTER TABLE posts ADD COLUMN code_language TEXT")
    
    # Migration: Add privacy settings columns to users table
    try:
        cursor.execute("SELECT profile_public FROM users LIMIT 1")
    except sqlite3.OperationalError:
        cursor.execute("ALTER TABLE users ADD COLUMN profile_public BOOLEAN DEFAULT 1")
        cursor.execute("ALTER TABLE users ADD COLUMN show_email BOOLEAN DEFAULT 0")
        cursor.execute("ALTER TABLE users ADD COLUMN show_activity BOOLEAN DEFAULT 1")
    
    # Migration: Add last_active column for online status tracking
    try:
        cursor.execute("SELECT last_active FROM users LIMIT 1")
    except sqlite3.OperationalError:
        cursor.execute("ALTER TABLE users ADD COLUMN last_active TIMESTAMP")
    
    # Create profile_views table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS profile_views (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        profile_user_id INTEGER NOT NULL,
        viewer_user_id INTEGER NOT NULL,
        viewed_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (profile_user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (viewer_user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create jobs table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        company_name TEXT NOT NULL,
        job_title TEXT NOT NULL,
        location TEXT NOT NULL,
        job_type TEXT NOT NULL,
        experience TEXT,
        salary TEXT,
        description TEXT NOT NULL,
        skills TEXT,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create job_applications table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS job_applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        status TEXT DEFAULT 'applied',
        applied_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(job_id, user_id)
    )
    ''')
    
    # Create skills table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS skills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        skill_name TEXT NOT NULL,
        proficiency TEXT DEFAULT 'intermediate',
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create endorsements table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS endorsements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        skill_id INTEGER NOT NULL,
        endorser_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (skill_id) REFERENCES skills (id) ON DELETE CASCADE,
        FOREIGN KEY (endorser_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(skill_id, endorser_id)
    )
    ''')
    
    # Create recommendations table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS recommendations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        recommender_id INTEGER NOT NULL,
        recommendation_text TEXT NOT NULL,
        relationship TEXT,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        FOREIGN KEY (recommender_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create achievements table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        badge_type TEXT NOT NULL,
        badge_name TEXT NOT NULL,
        description TEXT,
        earned_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create code_snippets table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS code_snippets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        code TEXT NOT NULL,
        language TEXT NOT NULL,
        is_public BOOLEAN DEFAULT 1,
        views_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create snippet_likes table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS snippet_likes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        snippet_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (snippet_id) REFERENCES code_snippets (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(snippet_id, user_id)
    )
    ''')
    
    # Create projects table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        required_skills TEXT,
        status TEXT DEFAULT 'open',
        created_by INTEGER NOT NULL,
        max_members INTEGER DEFAULT 5,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create project_members table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS project_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        role TEXT DEFAULT 'member',
        joined_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (project_id) REFERENCES projects (id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(project_id, user_id)
    )
    ''')
    
    # Create stories table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS stories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        media_url TEXT NOT NULL,
        media_type TEXT NOT NULL,
        caption TEXT,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        expires_at TIMESTAMP NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    )
    ''')
    
    # Create story_views table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS story_views (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        story_id INTEGER NOT NULL,
        viewer_id INTEGER NOT NULL,
        viewed_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (story_id) REFERENCES stories (id) ON DELETE CASCADE,
        FOREIGN KEY (viewer_id) REFERENCES users (id) ON DELETE CASCADE,
        UNIQUE(story_id, viewer_id)
    )
    ''')
    
    conn.commit()
    conn.close()

# Initialize the database when the app starts
init_db()

# Update user's last active timestamp (throttled to reduce DB load)
@app.before_request
def update_last_active():
    if 'user_id' in session:
        last_update = session.get('last_active_update', 0)
        current_time = datetime.now().timestamp()
        # Only update every 60 seconds to reduce database load
        if current_time - last_update > 60:
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute('UPDATE users SET last_active = datetime("now", "localtime") WHERE id = ?', (session['user_id'],))
                conn.commit()
                conn.close()
                session['last_active_update'] = current_time
            except:
                pass

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT is_admin FROM users WHERE id = ?', (session['user_id'],))
        user = cursor.fetchone()
        conn.close()
        
        if not user or not user['is_admin']:
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Input validation functions
def validate_username(username):
    """Validate username - must be 3-20 characters, alphanumeric and underscores only"""
    if not username or not re.match(r'^[a-zA-Z0-9_]{3,20}$', username):
        return False
    return True

def validate_email(email):
    """Validate email format"""
    if not email or not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return False
    return True

def validate_password(password):
    """Validate password - must be at least 8 characters with at least one number, one uppercase, and one special character"""
    if not password or len(password) < 8:
        return False
    if not re.search(r'[0-9]', password):
        return False
    if not re.search(r'[A-Z]', password):
        return False
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False
    return True

def generate_otp():
    """Generate a 6-digit OTP"""
    return str(random.randint(100000, 999999))

def get_smtp_config():
    """Get SMTP configuration from environment"""
    return {
        'server': os.getenv('SMTP_SERVER', 'smtp.gmail.com'),
        'port': int(os.getenv('SMTP_PORT', 587)),
        'email': os.getenv('SMTP_EMAIL'),
        'password': os.getenv('SMTP_PASSWORD')
    }

def send_email_html(to_email, subject, html_body):
    """Send email using SMTP configuration from .env"""
    try:
        config = get_smtp_config()
        if not config['email'] or not config['password']:
            print("SMTP credentials not configured")
            return False
        
        print(f"Sending email from: {config['email']}")  # Debug log
        
        msg = MIMEMultipart()
        msg['From'] = f"CodeVerse <{config['email']}>"
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(html_body, 'html'))
        
        server = smtplib.SMTP(config['server'], config['port'])
        server.starttls()
        server.login(config['email'], config['password'])
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

def send_otp_email(email, otp, purpose='registration'):
    """Send OTP via email"""
    try:
        if purpose == 'verification':
            subject = 'CodeVerse - Verify Your Email Address'
            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; padding: 20px; background-color: #f5f5f5;">
                <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; padding: 30px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <div style="display: inline-block; width: 60px; height: 60px; background: linear-gradient(135deg, #0095f6 0%, #00d4ff 100%); border-radius: 50%; line-height: 60px; color: white; font-size: 32px; font-weight: bold;">V</div>
                        <h2 style="color: #262626; margin-top: 15px;">Verify Your Email</h2>
                    </div>
                    <p style="color: #8e8e8e; font-size: 16px; line-height: 1.6;">To complete your email verification, please use the following code:</p>
                    <div style="background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%); padding: 20px; border-radius: 10px; text-align: center; margin: 25px 0;">
                        <h1 style="color: #0095f6; letter-spacing: 8px; margin: 0; font-size: 36px;">{otp}</h1>
                    </div>
                    <p style="color: #8e8e8e; font-size: 14px;">⏱️ This code will expire in <strong>10 minutes</strong>.</p>
                    <p style="color: #8e8e8e; font-size: 14px; margin-top: 20px;">If you didn't request this verification, please ignore this email.</p>
                    <hr style="border: none; border-top: 1px solid #dbdbdb; margin: 30px 0;">
                    <p style="color: #8e8e8e; font-size: 12px; text-align: center;">© 2024 CodeVerse. All rights reserved.</p>
                </div>
            </body>
            </html>
            """
        else:  # registration
            subject = 'CodeVerse - Complete Your Registration'
            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; padding: 20px; background-color: #f5f5f5;">
                <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 12px; padding: 30px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <div style="display: inline-block; width: 60px; height: 60px; background: linear-gradient(135deg, #0095f6 0%, #00d4ff 100%); border-radius: 50%; line-height: 60px; color: white; font-size: 32px; font-weight: bold;">V</div>
                        <h2 style="color: #262626; margin-top: 15px;">Welcome to CodeVerse!</h2>
                    </div>
                    <p style="color: #8e8e8e; font-size: 16px; line-height: 1.6;">Thank you for signing up! To complete your registration, please verify your email address with the code below:</p>
                    <div style="background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%); padding: 20px; border-radius: 10px; text-align: center; margin: 25px 0;">
                        <h1 style="color: #0095f6; letter-spacing: 8px; margin: 0; font-size: 36px;">{otp}</h1>
                    </div>
                    <p style="color: #8e8e8e; font-size: 14px;">⏱️ This code will expire in <strong>10 minutes</strong>.</p>
                    <p style="color: #8e8e8e; font-size: 14px; margin-top: 20px;">If you didn't create an account, please ignore this email.</p>
                    <hr style="border: none; border-top: 1px solid #dbdbdb; margin: 30px 0;">
                    <p style="color: #8e8e8e; font-size: 12px; text-align: center;">© 2024 CodeVerse. All rights reserved.</p>
                </div>
            </body>
            </html>
            """
        
        return send_email_html(email, subject, html_body)
    except Exception as e:
        print(f"Error sending OTP email: {e}")
        return False

def send_welcome_email(email, full_name, username, password):
    """Send welcome email after successful registration"""
    try:
        subject = '🎉 Welcome to CodeVerse - Your Journey Begins!'
        html_body = f"""
        <html>
        <body style="font-family: 'Segoe UI', Arial, sans-serif; margin: 0; padding: 0; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);">
            <div style="max-width: 600px; margin: 40px auto; background-color: white; border-radius: 15px; overflow: hidden; box-shadow: 0 10px 40px rgba(0,0,0,0.2);">
                <!-- Header -->
                <div style="background: linear-gradient(135deg, #0095f6 0%, #00d4ff 100%); padding: 40px 30px; text-align: center;">
                    <h1 style="color: white; margin: 0; font-size: 32px; text-shadow: 2px 2px 4px rgba(0,0,0,0.2);">🚀 Welcome to CodeVerse!</h1>
                    <p style="color: rgba(255,255,255,0.9); margin: 10px 0 0 0; font-size: 16px;">Where Developers Connect & Innovate</p>
                </div>
                
                <!-- Content -->
                <div style="padding: 40px 30px;">
                    <p style="font-size: 18px; color: #333; margin: 0 0 20px 0;">Hi <strong style="color: #0095f6;">{full_name}</strong>,</p>
                    
                    <p style="font-size: 16px; color: #555; line-height: 1.6;">🎊 Congratulations! Your CodeVerse account has been successfully created. You're now part of an amazing community of developers!</p>
                    
                    <!-- Credentials Box -->
                    <div style="background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%); padding: 25px; border-radius: 10px; margin: 25px 0; border-left: 4px solid #0095f6;">
                        <h3 style="margin: 0 0 15px 0; color: #333; font-size: 18px;">🔐 Your Login Credentials</h3>
                        <div style="background: white; padding: 15px; border-radius: 8px; margin-bottom: 10px;">
                            <p style="margin: 0; color: #666; font-size: 14px;">Username</p>
                            <p style="margin: 5px 0 0 0; color: #0095f6; font-size: 18px; font-weight: bold;">{username}</p>
                        </div>
                        <div style="background: white; padding: 15px; border-radius: 8px; margin-bottom: 10px;">
                            <p style="margin: 0; color: #666; font-size: 14px;">Email</p>
                            <p style="margin: 5px 0 0 0; color: #0095f6; font-size: 16px; font-weight: bold;">{email}</p>
                        </div>
                        <div style="background: white; padding: 15px; border-radius: 8px;">
                            <p style="margin: 0; color: #666; font-size: 14px;">Password</p>
                            <p style="margin: 5px 0 0 0; color: #333; font-size: 16px; font-family: 'Courier New', monospace; font-weight: bold;">{password}</p>
                        </div>
                        <p style="margin: 15px 0 0 0; color: #e74c3c; font-size: 13px;">⚠️ Please keep this information secure and change your password after first login.</p>
                    </div>
                    
                    <!-- Features -->
                    <div style="margin: 30px 0;">
                        <h3 style="color: #333; font-size: 20px; margin-bottom: 15px;">✨ What You Can Do:</h3>
                        <div style="display: table; width: 100%;">
                            <div style="display: table-row;">
                                <div style="display: table-cell; padding: 10px 0;">🌐 <strong>Connect</strong> with developers worldwide</div>
                            </div>
                            <div style="display: table-row;">
                                <div style="display: table-cell; padding: 10px 0;">💻 <strong>Share</strong> your code and projects</div>
                            </div>
                            <div style="display: table-row;">
                                <div style="display: table-cell; padding: 10px 0;">🤝 <strong>Collaborate</strong> on exciting projects</div>
                            </div>
                            <div style="display: table-row;">
                                <div style="display: table-cell; padding: 10px 0;">📚 <strong>Learn</strong> from the community</div>
                            </div>
                            <div style="display: table-row;">
                                <div style="display: table-cell; padding: 10px 0;">🚀 <strong>Build</strong> your professional network</div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- CTA Button -->
                    <div style="text-align: center; margin: 35px 0;">
                        <a href="http://localhost:5000/login" style="display: inline-block; background: linear-gradient(135deg, #0095f6 0%, #00d4ff 100%); color: white; padding: 15px 40px; text-decoration: none; border-radius: 50px; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(0,149,246,0.4); transition: all 0.3s;">🎯 Start Your Journey</a>
                    </div>
                    
                    <p style="font-size: 14px; color: #888; text-align: center; margin: 20px 0 0 0; line-height: 1.6;">Need help? Contact us at support@codeverse.com<br/>Happy Coding! 💙</p>
                </div>
                
                <!-- Footer -->
                <div style="background-color: #f8f9fa; padding: 20px 30px; text-align: center; border-top: 1px solid #e0e0e0;">
                    <p style="margin: 0; color: #999; font-size: 12px;">© 2024 CodeVerse. All rights reserved.</p>
                    <p style="margin: 5px 0 0 0; color: #999; font-size: 12px;">This is an automated message, please do not reply.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return send_email_html(email, subject, html_body)
    except Exception as e:
        print(f"Error sending welcome email: {e}")
        return False

# Routes
@app.route('/')
@login_required
def index():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get user data if logged in
    user_data = None
    followers_count = 0
    following_count = 0
    
    if 'user_id' in session:
        # Get current user's connection count
        cursor.execute('SELECT COUNT(*) as count FROM followers WHERE following_id = ?', (session['user_id'],))
        connections_count = cursor.fetchone()['count']
        
        # Get profile views count (unique viewers)
        cursor.execute('SELECT COUNT(DISTINCT viewer_user_id) as count FROM profile_views WHERE profile_user_id = ?', (session['user_id'],))
        profile_views_count = cursor.fetchone()['count']
        
        # Get current user's profile image, full name and bio
        cursor.execute('SELECT full_name, profile_image, bio FROM users WHERE id = ?', (session['user_id'],))
        user_profile = cursor.fetchone()
        
        # Get profile image from session if available, otherwise from database
        profile_image = session.get('profile_image')
        if not profile_image and user_profile and user_profile['profile_image']:
            profile_image = user_profile['profile_image']
        
        user_data = {
            'full_name': user_profile['full_name'] if user_profile else session.get('username', 'User'),
            'connections_count': connections_count,
            'profile_views_count': profile_views_count,
            'profile_image': profile_image or get_profile_image('', session.get('username', 'User')),
            'bio': user_profile['bio'] if user_profile else ''
        }
        
        # Update session with the latest profile image
        if profile_image:
            session['profile_image'] = profile_image
    
    # Get all posts from other users (exclude logged-in user's own posts)
    if 'user_id' in session:
        cursor.execute('''
            SELECT p.id, p.content, p.tags, p.image_url, p.code, p.code_language, p.created_at,
                   u.id as user_id, u.full_name, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM post_likes WHERE post_id = p.id) as likes_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comments_count,
                   EXISTS(SELECT 1 FROM post_likes WHERE post_id = p.id AND user_id = ?) as user_liked
            FROM posts p
            JOIN users u ON p.user_id = u.id
            WHERE p.user_id != ?
            ORDER BY p.created_at DESC
        ''', (session['user_id'], session['user_id']))
    else:
        cursor.execute('''
            SELECT p.id, p.content, p.tags, p.image_url, p.code, p.code_language, p.created_at,
                   u.id as user_id, u.full_name, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM post_likes WHERE post_id = p.id) as likes_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comments_count,
                   0 as user_liked
            FROM posts p
            JOIN users u ON p.user_id = u.id
            ORDER BY p.created_at DESC
        ''')
    
    posts_raw = cursor.fetchall()
    posts = [dict(p) for p in posts_raw]
    for post in posts:
        post['profile_image'] = get_profile_image(post['profile_image'], post['username'])
    
    # Get all users for suggestions (exclude current user if logged in)
    if 'user_id' in session:
        cursor.execute('''
            SELECT u.id, u.full_name, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM followers WHERE following_id = u.id) as connections_count,
                   EXISTS(SELECT 1 FROM followers WHERE follower_id = ? AND following_id = u.id) as is_connected,
                   EXISTS(SELECT 1 FROM followers WHERE follower_id = u.id AND following_id = ?) as connected_to_you
            FROM users u
            WHERE u.id != ?
            ORDER BY connections_count DESC
            LIMIT 5
        ''', (session['user_id'], session['user_id'], session['user_id']))
    else:
        cursor.execute('''
            SELECT u.id, u.full_name, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM followers WHERE following_id = u.id) as connections_count,
                   0 as is_connected
            FROM users u
            ORDER BY connections_count DESC
            LIMIT 5
        ''')
    
    suggested_users_raw = cursor.fetchall()
    suggested_users = [dict(u) for u in suggested_users_raw]
    for user in suggested_users:
        user['profile_image'] = get_profile_image(user['profile_image'], user['username'])
    
    # Get trending tags from all posts
    cursor.execute('SELECT tags FROM posts WHERE tags IS NOT NULL AND tags != ""')
    all_tags_rows = cursor.fetchall()
    
    # Count tag occurrences
    tag_counts = {}
    for row in all_tags_rows:
        if row['tags']:
            tags = row['tags'].split()
            for tag in tags:
                tag = tag.strip()
                if tag:
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1
    
    # Get top 5 trending tags
    trending_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    
    conn.close()
    
    return render_template('index.html', 
                         posts=posts, 
                         user_data=user_data,
                         suggested_users=suggested_users,
                         trending_tags=trending_tags)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        # Validate inputs
        errors = []
        if not full_name or len(full_name) < 2:
            errors.append('Full name must be at least 2 characters')
        
        if not validate_username(username):
            errors.append('Username must be 3-20 characters and contain only letters, numbers, and underscores')
        
        if not validate_email(email):
            errors.append('Please enter a valid email address')
        
        if not validate_password(password):
            errors.append('Password must be at least 8 characters and include at least one number, one uppercase letter, and one special character')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('signup.html')
        
        # Check if username or email already exists
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE username = ? OR email = ?', (username, email))
        existing_user = cursor.fetchone()
        
        if existing_user:
            conn.close()
            flash('Username or email already exists', 'error')
            return render_template('signup.html')
        
        # Generate OTP
        otp = generate_otp()
        expires_at = datetime.now() + timedelta(minutes=10)
        
        # Store OTP in database
        cursor.execute('DELETE FROM otp_codes WHERE email = ?', (email,))
        cursor.execute(
            'INSERT INTO otp_codes (email, otp_code, expires_at) VALUES (?, ?, ?)',
            (email, otp, expires_at)
        )
        conn.commit()
        conn.close()
        
        # Send OTP email
        if send_otp_email(email, otp):
            # Hash password and store user data in session temporarily
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
            session['temp_user'] = {
                'full_name': full_name,
                'username': username,
                'email': email,
                'password': hashed_password.hex(),  # Store as hex string
                'plain_password': password  # Store plain password for welcome email
            }
            flash('OTP sent to your email. Please verify.', 'success')
            return redirect(url_for('verify_otp'))
        else:
            flash('Failed to send OTP. Please check SMTP configuration.', 'error')
            return render_template('signup.html')
    
    return render_template('signup.html')

@app.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    if 'temp_user' not in session:
        flash('Please sign up first', 'error')
        return redirect(url_for('signup'))
    
    if request.method == 'POST':
        otp_input = request.form.get('otp', '').strip()
        email = session['temp_user']['email']
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check OTP
        cursor.execute(
            'SELECT otp_code, expires_at FROM otp_codes WHERE email = ? ORDER BY created_at DESC LIMIT 1',
            (email,)
        )
        otp_record = cursor.fetchone()
        
        if not otp_record:
            conn.close()
            flash('OTP not found. Please sign up again.', 'error')
            return redirect(url_for('signup'))
        
        # Check if OTP expired
        if datetime.now() > datetime.fromisoformat(otp_record['expires_at']):
            conn.close()
            flash('OTP expired. Please sign up again.', 'error')
            session.pop('temp_user', None)
            return redirect(url_for('signup'))
        
        # Verify OTP
        if otp_input == otp_record['otp_code']:
            # Create user account
            temp_user = session['temp_user']
            try:
                # Convert hex string back to bytes
                password_hash = bytes.fromhex(temp_user['password'])
                cursor.execute(
                    'INSERT INTO users (full_name, username, email, password_hash, is_verified) VALUES (?, ?, ?, ?, 1)',
                    (temp_user['full_name'], temp_user['username'], temp_user['email'], password_hash)
                )
                conn.commit()
                
                # Delete used OTP
                cursor.execute('DELETE FROM otp_codes WHERE email = ?', (email,))
                conn.commit()
                conn.close()
                
                # Send welcome email with credentials
                send_welcome_email(temp_user['email'], temp_user['full_name'], temp_user['username'], temp_user['plain_password'])
                
                # Clear temp session
                session.pop('temp_user', None)
                
                flash('Account created successfully! Please check your email for welcome message.', 'success')
                return redirect(url_for('login'))
            except sqlite3.Error as e:
                conn.close()
                flash(f'An error occurred: {str(e)}', 'error')
                return render_template('verify_otp.html')
        else:
            conn.close()
            flash('Invalid OTP. Please try again.', 'error')
            return render_template('verify_otp.html')
    
    return render_template('verify_otp.html', email=session['temp_user']['email'])

@app.route('/resend-otp', methods=['POST'])
def resend_otp():
    if 'temp_user' not in session:
        return jsonify({'success': False, 'message': 'Session expired'}), 400
    
    email = session['temp_user']['email']
    otp = generate_otp()
    expires_at = datetime.now() + timedelta(minutes=10)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Delete old OTP and insert new one
    cursor.execute('DELETE FROM otp_codes WHERE email = ?', (email,))
    cursor.execute(
        'INSERT INTO otp_codes (email, otp_code, expires_at) VALUES (?, ?, ?)',
        (email, otp, expires_at)
    )
    conn.commit()
    conn.close()
    
    if send_otp_email(email, otp):
        return jsonify({'success': True, 'message': 'OTP resent successfully'})
    else:
        return jsonify({'success': False, 'message': 'Failed to send OTP'}), 500

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if not username or not password:
            flash('Please enter both username and password', 'error')
            return render_template('login.html')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if user exists (can be username or email)
        cursor.execute('SELECT * FROM users WHERE username = ? OR email = ?', (username, username))
        user = cursor.fetchone()
        
        if user:
            # Convert password_hash to bytes if it's a string
            password_hash = user['password_hash']
            if isinstance(password_hash, str):
                password_hash = password_hash.encode('utf-8')
            
            if bcrypt.checkpw(password.encode('utf-8'), password_hash):
                # Set session variables
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['profile_image'] = get_profile_image(user['profile_image'], user['username'])
                session['full_name'] = user['full_name'] if user['full_name'] else user['username']
                
                conn.close()
                flash('Logged in successfully!', 'success')
                return redirect(url_for('index'))
        
        conn.close()
        flash('Invalid username or password', 'error')
        return render_template('login.html')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    # Clear session
    session.clear()
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

@app.route('/profile')
@app.route('/profile/<username>')
@login_required
def profile(username=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # If no username provided, show logged-in user's profile
    if username is None:
        user_id = session['user_id']
    else:
        # Get user by username
        cursor.execute('SELECT id FROM users WHERE username = ?', (username,))
        user_row = cursor.fetchone()
        if not user_row:
            conn.close()
            flash('User not found', 'error')
            return redirect(url_for('index'))
        user_id = user_row['id']
    
    # Get user data with privacy settings first
    cursor.execute('SELECT id, full_name, username, email, bio, profile_image, created_at, show_email, show_activity FROM users WHERE id = ?', (user_id,))
    user_row = cursor.fetchone()
    if user_row:
        user = dict(user_row)
        
        # If this is the current user's profile, check for updated profile image in session
        if user_id == session.get('user_id') and 'profile_image' in session:
            user['profile_image'] = session['profile_image']
        
        # Ensure we have a valid profile image URL
        user['profile_image'] = get_profile_image(user.get('profile_image', ''), user['username'])
        
        # Update session with the latest profile image if it's the current user
        if user_id == session.get('user_id'):
            session['profile_image'] = user['profile_image']
    else:
        user = None
    
    if not user:
        conn.close()
        flash('User not found', 'error')
        return redirect(url_for('index'))
    
    # Track profile view (only if viewing someone else's profile)
    if user_id != session['user_id']:
        cursor.execute('''
            INSERT INTO profile_views (profile_user_id, viewer_user_id) 
            VALUES (?, ?)
        ''', (user_id, session['user_id']))
        
        # Create notification for profile view only if no notification in last 24 hours
        cursor.execute('''
            SELECT created_at FROM notifications 
            WHERE user_id = ? AND actor_id = ? AND notification_type = 'profile_view'
            ORDER BY created_at DESC LIMIT 1
        ''', (user_id, session['user_id']))
        last_notif = cursor.fetchone()
        
        should_notify = True
        if last_notif:
            last_notif_time = datetime.fromisoformat(last_notif['created_at'])
            time_diff = datetime.now() - last_notif_time
            should_notify = time_diff.total_seconds() > 86400  # 24 hours
        
        if should_notify:
            cursor.execute('''
                INSERT INTO notifications (user_id, actor_id, notification_type) 
                VALUES (?, ?, 'profile_view')
            ''', (user_id, session['user_id']))
        
        conn.commit()
    
    # Get profile views count (all time unique viewers)
    cursor.execute('''
        SELECT COUNT(DISTINCT viewer_user_id) as count 
        FROM profile_views 
        WHERE profile_user_id = ?
    ''', (user_id,))
    profile_views_count = cursor.fetchone()['count']
    
    # Get current logged-in user's profile image for navbar
    cursor.execute('SELECT profile_image FROM users WHERE id = ?', (session['user_id'],))
    current_user = cursor.fetchone()
    current_user_profile_image = current_user['profile_image'] if current_user else ''
    
    # Get connections count
    cursor.execute('SELECT COUNT(*) as count FROM followers WHERE following_id = ?', (user_id,))
    connections_count = cursor.fetchone()['count']
    
    # Check if current user is connected to this profile
    is_connected = False
    connected_to_you = False
    if user_id != session['user_id']:
        cursor.execute('SELECT 1 FROM followers WHERE follower_id = ? AND following_id = ?', 
                      (session['user_id'], user_id))
        is_connected = cursor.fetchone() is not None
        
        # Check if this profile user is connected to the current user
        cursor.execute('SELECT 1 FROM followers WHERE follower_id = ? AND following_id = ?', 
                      (user_id, session['user_id']))
        connected_to_you = cursor.fetchone() is not None
    
    # Get user's posts count
    cursor.execute('SELECT COUNT(*) as count FROM posts WHERE user_id = ?', (user_id,))
    posts_count = cursor.fetchone()['count']
    
    # Get all posts for this user with likes and comments
    cursor.execute('''
        SELECT p.id, p.content, p.tags, p.image_url, p.code, p.code_language, p.created_at,
               (SELECT COUNT(*) FROM post_likes WHERE post_id = p.id) as likes_count,
               (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comments_count,
               EXISTS(SELECT 1 FROM post_likes WHERE post_id = p.id AND user_id = ?) as user_liked
        FROM posts p
        WHERE p.user_id = ?
        ORDER BY p.created_at DESC
    ''', (session['user_id'], user_id))
    posts = cursor.fetchall()
    
    # Get user skills with endorsement counts
    cursor.execute('''
        SELECT s.id, s.skill_name, s.proficiency,
               (SELECT COUNT(*) FROM endorsements WHERE skill_id = s.id) as endorsement_count,
               EXISTS(SELECT 1 FROM endorsements WHERE skill_id = s.id AND endorser_id = ?) as user_endorsed
        FROM skills s
        WHERE s.user_id = ?
        ORDER BY endorsement_count DESC
    ''', (session['user_id'], user_id))
    skills = cursor.fetchall()
    
    # Get user achievements
    cursor.execute('''
        SELECT badge_type, badge_name, description, earned_at
        FROM achievements
        WHERE user_id = ?
        ORDER BY earned_at DESC
    ''', (user_id,))
    achievements = cursor.fetchall()
    
    # Get recommendations
    cursor.execute('''
        SELECT r.recommendation_text, r.relationship, r.created_at,
               u.username, u.full_name, u.profile_image
        FROM recommendations r
        JOIN users u ON r.recommender_id = u.id
        WHERE r.user_id = ?
        ORDER BY r.created_at DESC
    ''', (user_id,))
    recommendations = cursor.fetchall()
    
    is_own_profile = (user_id == session['user_id'])
    
    conn.close()
    
    return render_template('profile.html', 
                         user=user, 
                         connections_count=connections_count,
                         posts_count=posts_count,
                         profile_views_count=profile_views_count,
                         is_connected=is_connected,
                         connected_to_you=connected_to_you,
                         is_own_profile=is_own_profile,
                         posts=posts,
                         skills=skills,
                         achievements=achievements,
                         recommendations=recommendations,
                         current_user_profile_image=current_user_profile_image)

@app.route('/connections/<username>')
@login_required
def connections_page(username):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, username FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    if not user:
        conn.close()
        flash('User not found', 'error')
        return redirect(url_for('index'))
    
    cursor.execute('''
        SELECT u.id, u.username, u.profile_image, u.bio
        FROM followers f
        JOIN users u ON f.follower_id = u.id
        WHERE f.following_id = ?
        ORDER BY f.created_at DESC
    ''', (user['id'],))
    connections_raw = cursor.fetchall()
    
    connections = []
    for conn_user in connections_raw:
        cursor.execute('SELECT 1 FROM followers WHERE follower_id = ? AND following_id = ?',
                      (session['user_id'], conn_user['id']))
        is_connected = cursor.fetchone() is not None
        connections.append({
            'id': conn_user['id'],
            'username': conn_user['username'],
            'profile_image': conn_user['profile_image'],
            'bio': conn_user['bio'],
            'is_connected': is_connected
        })
    
    conn.close()
    return render_template('connections.html', user=user, connections=connections)

@app.route('/api/connect/<int:user_id>', methods=['POST'])
@login_required
def connect_user(user_id):
    """Connect with a user"""
    if user_id == session['user_id']:
        return jsonify({'success': False, 'message': 'You cannot connect with yourself'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if user exists
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        # Check if already connected
        cursor.execute('SELECT 1 FROM followers WHERE follower_id = ? AND following_id = ?', 
                      (session['user_id'], user_id))
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Already connected'}), 400
        
        # Create connection relationship
        cursor.execute('INSERT INTO followers (follower_id, following_id) VALUES (?, ?)', 
                      (session['user_id'], user_id))
        
        # Create notification for the connected user
        cursor.execute('''
            INSERT INTO notifications (user_id, actor_id, notification_type) 
            VALUES (?, ?, 'connect')
        ''', (user_id, session['user_id']))
        
        conn.commit()
        conn.close()
        
        # Check and award achievements for both users
        check_and_award_achievements(session['user_id'])
        check_and_award_achievements(user_id)
        
        # Get updated connections count
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM followers WHERE following_id = ?', (user_id,))
        connections_count = cursor.fetchone()['count']
        conn.close()
        
        return jsonify({'success': True, 'connections_count': connections_count})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/disconnect/<int:user_id>', methods=['POST'])
@login_required
def disconnect_user(user_id):
    """Disconnect from a user"""
    if user_id == session['user_id']:
        return jsonify({'success': False, 'message': 'Invalid action'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Delete connection relationship
        cursor.execute('DELETE FROM followers WHERE follower_id = ? AND following_id = ?', 
                      (session['user_id'], user_id))
        
        # Delete the connect notification
        cursor.execute('''
            DELETE FROM notifications 
            WHERE user_id = ? AND actor_id = ? AND notification_type = 'connect'
        ''', (user_id, session['user_id']))
        
        conn.commit()
        
        # Get updated connections count
        cursor.execute('SELECT COUNT(*) as count FROM followers WHERE following_id = ?', (user_id,))
        connections_count = cursor.fetchone()['count']
        
        conn.close()
        return jsonify({'success': True, 'connections_count': connections_count})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

# Backward compatibility: old follow/unfollow routes redirect to new connect/disconnect
@app.route('/api/follow/<int:user_id>', methods=['POST'])
@login_required
def follow_user(user_id):
    """Backward compatibility - redirects to connect"""
    return connect_user(user_id)

@app.route('/api/unfollow/<int:user_id>', methods=['POST'])
@login_required
def unfollow_user(user_id):
    """Backward compatibility - redirects to disconnect"""
    return disconnect_user(user_id)

@app.route('/api/like/<int:post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    """Like a post"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if post exists and get post owner
        cursor.execute('SELECT id, user_id FROM posts WHERE id = ?', (post_id,))
        post = cursor.fetchone()
        if not post:
            conn.close()
            return jsonify({'success': False, 'message': 'Post not found'}), 404
        
        post_owner_id = post['user_id']
        
        # Check if already liked
        cursor.execute('SELECT 1 FROM post_likes WHERE user_id = ? AND post_id = ?', 
                      (session['user_id'], post_id))
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Already liked'}), 400
        
        # Create like
        cursor.execute('INSERT INTO post_likes (user_id, post_id) VALUES (?, ?)', 
                      (session['user_id'], post_id))
        conn.commit()
        
        # Create notification for post owner (only if not liking own post)
        if post_owner_id != session['user_id']:
            cursor.execute('''
                INSERT INTO notifications (user_id, actor_id, notification_type, post_id) 
                VALUES (?, ?, 'like', ?)
            ''', (post_owner_id, session['user_id'], post_id))
            conn.commit()
        
        # Get updated like count
        cursor.execute('SELECT COUNT(*) as count FROM post_likes WHERE post_id = ?', (post_id,))
        likes_count = cursor.fetchone()['count']
        
        conn.close()
        return jsonify({'success': True, 'likes_count': likes_count})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/unlike/<int:post_id>', methods=['POST'])
@login_required
def unlike_post(post_id):
    """Unlike a post"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Delete like
        cursor.execute('DELETE FROM post_likes WHERE user_id = ? AND post_id = ?', 
                      (session['user_id'], post_id))
        conn.commit()
        
        # Get updated like count
        cursor.execute('SELECT COUNT(*) as count FROM post_likes WHERE post_id = ?', (post_id,))
        likes_count = cursor.fetchone()['count']
        
        conn.close()
        return jsonify({'success': True, 'likes_count': likes_count})
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/comment/<int:post_id>', methods=['POST'])
@login_required
def add_comment(post_id):
    """Add a comment to a post"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Get comment text from request
        comment_text = request.json.get('comment_text', '').strip()
        
        if not comment_text:
            conn.close()
            return jsonify({'success': False, 'message': 'Comment cannot be empty'}), 400
        
        # Check if post exists and get post owner
        cursor.execute('SELECT id, user_id FROM posts WHERE id = ?', (post_id,))
        post = cursor.fetchone()
        if not post:
            conn.close()
            return jsonify({'success': False, 'message': 'Post not found'}), 404
        
        post_owner_id = post['user_id']
        
        # Insert comment
        cursor.execute(
            'INSERT INTO comments (user_id, post_id, comment_text) VALUES (?, ?, ?)',
            (session['user_id'], post_id, comment_text)
        )
        conn.commit()
        comment_id = cursor.lastrowid
        
        # Create notification for post owner (only if not commenting on own post)
        if post_owner_id != session['user_id']:
            cursor.execute('''
                INSERT INTO notifications (user_id, actor_id, notification_type, post_id) 
                VALUES (?, ?, 'comment', ?)
            ''', (post_owner_id, session['user_id'], post_id))
            conn.commit()
        
        # Get updated comment count
        cursor.execute('SELECT COUNT(*) as count FROM comments WHERE post_id = ?', (post_id,))
        comments_count = cursor.fetchone()['count']
        
        # Get the new comment with username
        cursor.execute('''
            SELECT c.id, c.comment_text, c.created_at, u.username
            FROM comments c
            JOIN users u ON c.user_id = u.id
            WHERE c.id = ?
        ''', (comment_id,))
        new_comment = cursor.fetchone()
        
        conn.close()
        return jsonify({
            'success': True,
            'comments_count': comments_count,
            'comment': {
                'id': new_comment['id'],
                'username': new_comment['username'],
                'comment_text': new_comment['comment_text'],
                'created_at': new_comment['created_at']
            }
        })
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/post/<int:post_id>/likes', methods=['GET'])
@login_required
def get_post_likes(post_id):
    """Get list of users who liked a post"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get users who liked this post
        cursor.execute('''
            SELECT u.id, u.username, u.profile_image
            FROM post_likes pl
            JOIN users u ON pl.user_id = u.id
            WHERE pl.post_id = ?
            ORDER BY pl.created_at DESC
        ''', (post_id,))
        
        likes = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts
        likes_list = [{
            'id': like['id'],
            'username': like['username'],
            'profile_image': like['profile_image']
        } for like in likes]
        
        return jsonify({
            'success': True,
            'likes': likes_list
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/post/<int:post_id>/comments', methods=['GET'])
@login_required
def get_post_comments(post_id):
    """Get list of comments for a post"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get comments for this post
        cursor.execute('''
            SELECT c.id, c.comment_text, c.created_at, 
                   u.id as user_id, u.username, u.profile_image
            FROM comments c
            JOIN users u ON c.user_id = u.id
            WHERE c.post_id = ?
            ORDER BY c.created_at DESC
        ''', (post_id,))
        
        comments = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts
        comments_list = [{
            'id': comment['id'],
            'username': comment['username'],
            'profile_image': comment['profile_image'],
            'comment_text': comment['comment_text'],
            'created_at': comment['created_at']
        } for comment in comments]
        
        return jsonify({
            'success': True,
            'comments': comments_list
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/user/<int:user_id>/connections', methods=['GET'])
@login_required
def get_user_connections(user_id):
    """Get list of connections for a user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get connections
        cursor.execute('''
            SELECT u.id, u.username, u.profile_image, u.bio
            FROM followers f
            JOIN users u ON f.follower_id = u.id
            WHERE f.following_id = ?
            ORDER BY f.created_at DESC
        ''', (user_id,))
        
        connections = cursor.fetchall()
        
        # Check if current user is connected to each of these users
        current_user_id = session.get('user_id')
        connections_list = []
        for connection in connections:
            cursor.execute('''
                SELECT 1 FROM followers 
                WHERE follower_id = ? AND following_id = ?
            ''', (current_user_id, connection['id']))
            is_connected = cursor.fetchone() is not None
            
            connections_list.append({
                'id': connection['id'],
                'username': connection['username'],
                'profile_image': connection['profile_image'],
                'bio': connection['bio'],
                'is_connected': is_connected
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'connections': connections_list
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/profile-views', methods=['GET'])
@login_required
def get_profile_views():
    """Get list of users who viewed the current user's profile"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT DISTINCT u.id, u.username, u.full_name, u.profile_image, 
                   MAX(pv.viewed_at) as viewed_at
            FROM profile_views pv
            JOIN users u ON pv.viewer_user_id = u.id
            WHERE pv.profile_user_id = ?
            GROUP BY u.id
            ORDER BY viewed_at DESC
        ''', (session['user_id'],))
        
        views = cursor.fetchall()
        conn.close()
        
        views_list = [{
            'id': view['id'],
            'username': view['username'],
            'full_name': view['full_name'],
            'profile_image': view['profile_image'],
            'viewed_at': view['viewed_at']
        } for view in views]
        
        return jsonify({
            'success': True,
            'views': views_list
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/user/<int:user_id>/connecting', methods=['GET'])
@login_required
def get_user_connecting(user_id):
    """Get list of users that this user is connected to"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get connecting
        cursor.execute('''
            SELECT u.id, u.username, u.profile_image, u.bio
            FROM followers f
            JOIN users u ON f.following_id = u.id
            WHERE f.follower_id = ?
            ORDER BY f.created_at DESC
        ''', (user_id,))
        
        connecting = cursor.fetchall()
        
        # Check if current user is connected to each of these users
        current_user_id = session.get('user_id')
        connecting_list = []
        for user in connecting:
            cursor.execute('''
                SELECT 1 FROM followers 
                WHERE follower_id = ? AND following_id = ?
            ''', (current_user_id, user['id']))
            is_connected = cursor.fetchone() is not None
            
            connecting_list.append({
                'id': user['id'],
                'username': user['username'],
                'profile_image': user['profile_image'],
                'bio': user['bio'],
                'is_connected': is_connected,
                'is_self': user['id'] == current_user_id
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'connecting': connecting_list
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/create-post', methods=['POST'])
@login_required
def create_post():
    """Create a new post"""
    try:
        data = request.get_json()
        content = data.get('content', '').strip()
        tags = data.get('tags', '').strip()
        image_url = data.get('image_url', '').strip()
        code = data.get('code', '').strip()
        code_language = data.get('code_language', '').strip()
        
        if not content and not code:
            return jsonify({'success': False, 'message': 'Post content or code cannot be empty'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Insert new post with tags and code
        cursor.execute(
            'INSERT INTO posts (user_id, content, tags, image_url, code, code_language) VALUES (?, ?, ?, ?, ?, ?)',
            (session['user_id'], content if content else None, tags if tags else None, 
             image_url if image_url else None, code if code else None, code_language if code_language else None)
        )
        post_id = cursor.lastrowid
        conn.commit()
        
        # Check and award achievements
        check_and_award_achievements(session['user_id'])
        
        # Get the created post with user info
        cursor.execute('''
            SELECT p.id, p.content, p.image_url, p.created_at,
                   u.id as user_id, u.username, u.profile_image
            FROM posts p
            JOIN users u ON p.user_id = u.id
            WHERE p.id = ?
        ''', (post_id,))
        
        post = cursor.fetchone()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Post created successfully!',
            'post': {
                'id': post['id'],
                'content': post['content'],
                'image_url': post['image_url'],
                'created_at': post['created_at'],
                'username': post['username'],
                'profile_image': post['profile_image'],
                'likes_count': 0,
                'comments_count': 0,
                'user_liked': False
            }
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/delete-post/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    """Delete a post (only by the post owner)"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Check if post exists and belongs to the current user
        cursor.execute('SELECT user_id FROM posts WHERE id = ?', (post_id,))
        post = cursor.fetchone()
        
        if not post:
            conn.close()
            return jsonify({'success': False, 'message': 'Post not found'}), 404
        
        if post['user_id'] != session['user_id']:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Delete the post (CASCADE will delete likes, comments, and notifications)
        cursor.execute('DELETE FROM posts WHERE id = ?', (post_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Post deleted successfully'})
    
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/post/<int:post_id>')
@login_required
def view_post(post_id):
    """View a single post"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Get the post with user details
        cursor.execute('''
            SELECT p.id, p.content, p.tags, p.image_url, p.code, p.code_language, p.created_at, p.user_id,
                   u.full_name, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM post_likes WHERE post_id = p.id) as likes_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comments_count,
                   EXISTS(SELECT 1 FROM post_likes WHERE post_id = p.id AND user_id = ?) as user_liked
            FROM posts p
            JOIN users u ON p.user_id = u.id
            WHERE p.id = ?
        ''', (session['user_id'], post_id))
        
        post = cursor.fetchone()
        
        if not post:
            conn.close()
            flash('Post not found', 'error')
            return redirect(url_for('index'))
        
        # Get current user's profile image for navbar
        cursor.execute('SELECT profile_image FROM users WHERE id = ?', (session['user_id'],))
        current_user = cursor.fetchone()
        current_user_profile_image = current_user['profile_image'] if current_user else ''
        
        conn.close()
        
        # Redirect to the post owner's profile page (where the post is displayed)
        return redirect(url_for('profile', username=post['username']) + f'#post-{post_id}')
        
    except sqlite3.Error as e:
        conn.close()
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/users')
@login_required
def users_list():
    """Show list of suggested users to connect"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get users not connected yet, ordered by mutual connections
    cursor.execute('''
        SELECT u.id, u.username, u.email, u.profile_image, u.created_at,
               (SELECT COUNT(*) FROM followers WHERE following_id = u.id) as connections_count,
               0 as is_connected,
               EXISTS(SELECT 1 FROM followers WHERE follower_id = u.id AND following_id = ?) as connected_to_you
        FROM users u
        WHERE u.id != ?
        AND NOT EXISTS(SELECT 1 FROM followers WHERE follower_id = ? AND following_id = u.id)
        ORDER BY connections_count DESC
        LIMIT 20
    ''', (session['user_id'], session['user_id'], session['user_id']))
    
    users_raw = cursor.fetchall()
    users = [dict(u) for u in users_raw]
    for user in users:
        user['profile_image'] = get_profile_image(user['profile_image'], user['username'])
    
    # Get current user's profile image for navbar
    cursor.execute('SELECT profile_image FROM users WHERE id = ?', (session['user_id'],))
    current_user = cursor.fetchone()
    user_profile_image = current_user['profile_image'] if current_user else ''
    
    conn.close()
    
    return render_template('users.html', users=users, user_profile_image=user_profile_image)



@app.route('/settings')
@login_required
def settings():
    """Display settings page"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT email, is_verified, profile_public, show_email, show_activity FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    conn.close()
    return render_template('settings.html', user=user)

@app.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Change user password"""
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')
    
    if not current_password or not new_password or not confirm_password:
        flash('All fields are required', 'error')
        return redirect(url_for('settings'))
    
    if new_password != confirm_password:
        flash('New passwords do not match', 'error')
        return redirect(url_for('settings'))
    
    if not validate_password(new_password):
        flash('Password must be at least 8 characters with at least one number, one uppercase letter, and one special character', 'error')
        return redirect(url_for('settings'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get current user's password hash
    cursor.execute('SELECT password_hash FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        flash('User not found', 'error')
        return redirect(url_for('settings'))
    
    # Verify current password
    password_hash = user['password_hash']
    if isinstance(password_hash, str):
        password_hash = password_hash.encode('utf-8')
    
    if not bcrypt.checkpw(current_password.encode('utf-8'), password_hash):
        conn.close()
        flash('Current password is incorrect', 'error')
        return redirect(url_for('settings'))
    
    # Update password
    new_password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
    cursor.execute('UPDATE users SET password_hash = ? WHERE id = ?', (new_password_hash, session['user_id']))
    conn.commit()
    conn.close()
    
    flash('Password updated successfully!', 'success')
    return redirect(url_for('settings'))

@app.route('/send-verification-otp', methods=['POST'])
@login_required
def send_verification_otp():
    """Send verification OTP to user's email"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT email, is_verified FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        return jsonify({'success': False, 'message': 'User not found'}), 404
    
    if user['is_verified']:
        conn.close()
        return jsonify({'success': False, 'message': 'Email already verified'}), 400
    
    otp = generate_otp()
    expires_at = datetime.now() + timedelta(minutes=10)
    
    cursor.execute('DELETE FROM otp_codes WHERE email = ?', (user['email'],))
    cursor.execute('INSERT INTO otp_codes (email, otp_code, expires_at) VALUES (?, ?, ?)',
                  (user['email'], otp, expires_at))
    conn.commit()
    conn.close()
    
    if send_otp_email(user['email'], otp, purpose='verification'):
        return jsonify({'success': True, 'message': 'Verification code sent'})
    else:
        return jsonify({'success': False, 'message': 'Failed to send email'}), 500

@app.route('/verify-email-otp', methods=['POST'])
@login_required
def verify_email_otp():
    """Verify email with OTP"""
    data = request.get_json()
    otp_input = data.get('otp', '').strip()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        return jsonify({'success': False, 'message': 'User not found'}), 404
    
    cursor.execute('SELECT otp_code, expires_at FROM otp_codes WHERE email = ? ORDER BY created_at DESC LIMIT 1',
                  (user['email'],))
    otp_record = cursor.fetchone()
    
    if not otp_record:
        conn.close()
        return jsonify({'success': False, 'message': 'OTP not found'}), 404
    
    if datetime.now() > datetime.fromisoformat(otp_record['expires_at']):
        conn.close()
        return jsonify({'success': False, 'message': 'OTP expired'}), 400
    
    if otp_input == otp_record['otp_code']:
        cursor.execute('UPDATE users SET is_verified = 1 WHERE id = ?', (session['user_id'],))
        cursor.execute('DELETE FROM otp_codes WHERE email = ?', (user['email'],))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Email verified successfully'})
    else:
        conn.close()
        return jsonify({'success': False, 'message': 'Invalid OTP'}), 400

@app.route('/change-email', methods=['POST'])
@login_required
def change_email():
    """Change user email"""
    new_email = request.form.get('new_email', '').strip()
    password = request.form.get('password_confirm', '')
    
    if not new_email or not password:
        flash('All fields are required', 'error')
        return redirect(url_for('settings'))
    
    if not validate_email(new_email):
        flash('Please enter a valid email address', 'error')
        return redirect(url_for('settings'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT email, password_hash FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    
    if not user:
        conn.close()
        flash('User not found', 'error')
        return redirect(url_for('settings'))
    
    if user['email'] == new_email:
        conn.close()
        flash('New email is the same as current email', 'error')
        return redirect(url_for('settings'))
    
    password_hash = user['password_hash']
    if isinstance(password_hash, str):
        password_hash = password_hash.encode('utf-8')
    
    if not bcrypt.checkpw(password.encode('utf-8'), password_hash):
        conn.close()
        flash('Incorrect password', 'error')
        return redirect(url_for('settings'))
    
    cursor.execute('SELECT id FROM users WHERE email = ?', (new_email,))
    if cursor.fetchone():
        conn.close()
        flash('Email already in use', 'error')
        return redirect(url_for('settings'))
    
    cursor.execute('UPDATE users SET email = ?, is_verified = 0 WHERE id = ?', (new_email, session['user_id']))
    conn.commit()
    conn.close()
    
    flash('Email updated successfully! Please verify your new email.', 'success')
    return redirect(url_for('settings'))

@app.route('/update-privacy', methods=['POST'])
@login_required
def update_privacy():
    """Update privacy settings"""
    profile_public = 1 if request.form.get('profile_public') else 0
    show_email = 1 if request.form.get('show_email') else 0
    show_activity = 1 if request.form.get('show_activity') else 0
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE users SET profile_public = ?, show_email = ?, show_activity = ? WHERE id = ?',
        (profile_public, show_email, show_activity, session['user_id'])
    )
    conn.commit()
    conn.close()
    
    flash('Privacy settings updated successfully!', 'success')
    return redirect(url_for('settings'))

@app.route('/delete-account')
@login_required
def delete_account():
    """Delete user account"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Delete user account (CASCADE will delete all related data)
        cursor.execute('DELETE FROM users WHERE id = ?', (session['user_id'],))
        conn.commit()
        conn.close()
        
        # Clear session
        session.clear()
        
        flash('Your account has been deleted successfully', 'info')
        return redirect(url_for('signup'))
    except sqlite3.Error as e:
        conn.close()
        flash(f'An error occurred: {str(e)}', 'error')
        return redirect(url_for('settings'))

@app.route('/edit-profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    """Edit user profile"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        # Get form data
        full_name = request.form.get('full_name', '').strip()
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        bio = request.form.get('bio', '').strip()
        profile_image = request.form.get('profile_image', '').strip()
        
        # Handle file upload
        uploaded_file = request.files.get('profile_image_file')
        if uploaded_file and uploaded_file.filename:
            if allowed_file(uploaded_file.filename):
                # Check file size
                uploaded_file.seek(0, os.SEEK_END)
                file_size = uploaded_file.tell()
                uploaded_file.seek(0)
                
                if file_size > MAX_FILE_SIZE:
                    flash('File size exceeds 5MB limit', 'error')
                    cursor.execute('SELECT id, full_name, username, email, bio, profile_image FROM users WHERE id = ?', (session['user_id'],))
                    user = cursor.fetchone()
                    conn.close()
                    return render_template('edit_profile.html', user=user)
                
                try:
                    # Ensure the upload directory exists
                    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
                    
                    # Generate unique filename
                    filename = secure_filename(uploaded_file.filename)
                    if not filename:
                        raise ValueError('No file selected')
                        
                    # Get file extension
                    file_ext = filename.rsplit('.', 1)[1].lower() if '.' in filename else ''
                    if not file_ext or file_ext not in ALLOWED_EXTENSIONS:
                        raise ValueError('Invalid file type')
                        
                    # Create unique filename
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    unique_filename = f"{session['user_id']}_{timestamp}.{file_ext}"
                    
                    # Create full file path
                    filepath = os.path.join(UPLOAD_FOLDER, unique_filename)
                    
                    # Save the file
                    uploaded_file.save(filepath)
                    
                    # Convert to relative path for URL
                    relative_path = os.path.join('uploads', 'profile_images', unique_filename).replace('\\', '/')
                    profile_image = url_for('static', filename=relative_path)
                    
                except Exception as e:
                    conn.close()
                    flash(f'Error processing file: {str(e)}', 'error')
                    return redirect(url_for('edit_profile'))
            else:
                flash('Invalid file type. Please upload JPG, PNG, GIF, or WEBP', 'error')
                cursor.execute('SELECT id, full_name, username, email, bio, profile_image FROM users WHERE id = ?', (session['user_id'],))
                user = cursor.fetchone()
                conn.close()
                return render_template('edit_profile.html', user=user)
        
        # Validate inputs
        errors = []
        
        if not full_name or len(full_name) < 2:
            errors.append('Full name must be at least 2 characters')
        
        if not validate_username(username):
            errors.append('Username must be 3-20 characters and contain only letters, numbers, and underscores')
        
        if not validate_email(email):
            errors.append('Please enter a valid email address')
        
        if len(bio) > 500:
            errors.append('Bio must be 500 characters or less')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            cursor.execute('SELECT id, full_name, username, email, bio, profile_image FROM users WHERE id = ?', (session['user_id'],))
            user = cursor.fetchone()
            conn.close()
            return render_template('edit_profile.html', user=user)
        
        # Check if username or email is already taken by another user
        cursor.execute('SELECT id FROM users WHERE (username = ? OR email = ?) AND id != ?', 
                      (username, email, session['user_id']))
        existing_user = cursor.fetchone()
        
        if existing_user:
            conn.close()
            flash('Username or email already taken by another user', 'error')
            cursor = get_db_connection().cursor()
            cursor.execute('SELECT id, full_name, username, email, bio, profile_image FROM users WHERE id = ?', (session['user_id'],))
            user = cursor.fetchone()
            conn.close()
            return render_template('edit_profile.html', user=user)
        
        # Update user profile
        try:
            cursor.execute(
                'UPDATE users SET full_name = ?, username = ?, email = ?, bio = ?, profile_image = ? WHERE id = ?',
                (full_name, username, email, bio, profile_image, session['user_id'])
            )
            conn.commit()
            
            # Update session data
            session['username'] = username
            if profile_image:
                session['profile_image'] = profile_image
            
            # Clear any cached user data
            if 'user_data' in session:
                session.pop('user_data', None)
            
            conn.close()
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('profile'))
        except sqlite3.Error as e:
            conn.close()
            flash(f'An error occurred: {str(e)}', 'error')
            return redirect(url_for('edit_profile'))
    
    # GET request - show edit form
    cursor.execute('SELECT id, full_name, username, email, bio, profile_image, created_at FROM users WHERE id = ?', (session['user_id'],))
    user = cursor.fetchone()
    conn.close()
    
    if not user:
        flash('User not found', 'error')
        return redirect(url_for('index'))
    
    return render_template('edit_profile.html', user=user)

@app.route('/api/search', methods=['GET'])
@login_required
def search():
    """Search for users and posts"""
    query = request.args.get('q', '').strip()
    
    if not query:
        return jsonify({'success': False, 'message': 'Search query is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Search for users
        cursor.execute('''
            SELECT u.id, u.username, u.email, u.profile_image, u.bio,
                   (SELECT COUNT(*) FROM followers WHERE following_id = u.id) as connections_count,
                   EXISTS(SELECT 1 FROM followers WHERE follower_id = ? AND following_id = u.id) as is_connected
            FROM users u
            WHERE u.username LIKE ? OR u.email LIKE ? OR u.bio LIKE ?
            LIMIT 10
        ''', (session['user_id'], f'%{query}%', f'%{query}%', f'%{query}%'))
        users_rows = cursor.fetchall()
        users = [dict(row) for row in users_rows]
        
        # Search for posts (by content or tags)
        # Prepare search query - add # if searching for tags without it
        search_query = query
        tag_search_query = query if query.startswith('#') else f'#{query}'
        
        cursor.execute('''
            SELECT p.id, p.content, p.tags, p.image_url, p.created_at,
                   u.id as user_id, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM post_likes WHERE post_id = p.id) as likes_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comments_count
            FROM posts p
            JOIN users u ON p.user_id = u.id
            WHERE p.content LIKE ? COLLATE NOCASE 
               OR p.tags LIKE ? COLLATE NOCASE 
               OR p.tags LIKE ? COLLATE NOCASE
            ORDER BY p.created_at DESC
            LIMIT 10
        ''', (f'%{search_query}%', f'%{search_query}%', f'%{tag_search_query}%'))
        posts_rows = cursor.fetchall()
        posts = [dict(row) for row in posts_rows]
        
        # Search for code snippets (by title or description)
        cursor.execute('''
            SELECT s.id, s.title, s.description, s.language, s.created_at,
                   u.id as user_id, u.username, u.profile_image,
                   (SELECT COUNT(*) FROM snippet_likes WHERE snippet_id = s.id) as likes_count
            FROM code_snippets s
            JOIN users u ON s.user_id = u.id
            WHERE s.is_public = 1 AND (s.title LIKE ? COLLATE NOCASE OR s.description LIKE ? COLLATE NOCASE)
            ORDER BY s.created_at DESC
            LIMIT 10
        ''', (f'%{query}%', f'%{query}%'))
        snippets_rows = cursor.fetchall()
        snippets = [dict(row) for row in snippets_rows]
        
        conn.close()
        
        return jsonify({
            'success': True,
            'users': users,
            'posts': posts,
            'snippets': snippets
        })
    except sqlite3.Error as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/notifications')
@login_required
def notifications_page():
    """Display notifications page"""
    return render_template('notifications.html')

@app.route('/api/notifications', methods=['GET'])
@login_required
def get_notifications():
    """Get notifications for the current user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get notifications with actor details
        cursor.execute('''
            SELECT n.id, n.notification_type, n.is_read, n.created_at, n.post_id,
                   u.id as actor_id, u.username as actor_username, 
                   u.full_name as actor_full_name, u.profile_image as actor_profile_image
            FROM notifications n
            JOIN users u ON n.actor_id = u.id
            WHERE n.user_id = ?
            ORDER BY n.created_at DESC
            LIMIT 20
        ''', (session['user_id'],))
        
        notifications = cursor.fetchall()
        
        # Get unread count
        cursor.execute('SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0', 
                      (session['user_id'],))
        unread_count = cursor.fetchone()['count']
        
        conn.close()
        
        # Convert to list of dicts
        notifications_list = [{
            'id': notif['id'],
            'type': notif['notification_type'],
            'is_read': notif['is_read'],
            'created_at': notif['created_at'],
            'post_id': notif['post_id'],
            'actor': {
                'id': notif['actor_id'],
                'username': notif['actor_username'],
                'full_name': notif['actor_full_name'],
                'profile_image': notif['actor_profile_image']
            }
        } for notif in notifications]
        
        return jsonify({
            'success': True,
            'notifications': notifications_list,
            'unread_count': unread_count
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/mark-read', methods=['POST'])
@login_required
def mark_notifications_read():
    """Mark all notifications as read or a specific notification"""
    try:
        data = request.get_json() if request.is_json else {}
        notification_id = data.get('notification_id')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if notification_id:
            # Mark specific notification as read
            cursor.execute('UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?', 
                          (notification_id, session['user_id']))
        else:
            # Mark all notifications as read
            cursor.execute('UPDATE notifications SET is_read = 1 WHERE user_id = ?', 
                          (session['user_id'],))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/unread-count', methods=['GET'])
@login_required
def get_unread_count():
    """Get unread notifications count"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) as count FROM notifications WHERE user_id = ? AND is_read = 0', 
                      (session['user_id'],))
        unread_count = cursor.fetchone()['count']
        
        conn.close()
        
        return jsonify({
            'success': True,
            'unread_count': unread_count
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/<int:notification_id>/delete', methods=['POST'])
@login_required
def delete_notification(notification_id):
    """Delete a specific notification"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if notification belongs to current user
        cursor.execute('SELECT user_id FROM notifications WHERE id = ?', (notification_id,))
        notification = cursor.fetchone()
        
        if not notification:
            conn.close()
            return jsonify({'success': False, 'message': 'Notification not found'}), 404
        
        if notification['user_id'] != session['user_id']:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Delete the notification
        cursor.execute('DELETE FROM notifications WHERE id = ?', (notification_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Notification deleted'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/delete-all', methods=['POST'])
@login_required
def delete_all_notifications():
    """Delete all notifications for current user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM notifications WHERE user_id = ?', (session['user_id'],))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'All notifications deleted'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ========== MESSAGING ROUTES ==========

@app.route('/messages')
@app.route('/messages/<username>')
@login_required
def messages(username=None):
    """Display messages page"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get current user's profile image for navbar
    cursor.execute('SELECT profile_image FROM users WHERE id = ?', (session['user_id'],))
    current_user = cursor.fetchone()
    current_user_profile_image = current_user['profile_image'] if current_user else ''
    
    # Check if group parameter is provided
    selected_group_id = request.args.get('group')
    selected_group = None
    if selected_group_id:
        cursor.execute('SELECT id, name, description FROM groups WHERE id = ?', (selected_group_id,))
        selected_group = cursor.fetchone()
    
    # If username is provided, get that user's ID
    selected_user_id = None
    selected_user = None
    if username:
        cursor.execute('SELECT id, username, full_name, profile_image FROM users WHERE username = ?', (username,))
        selected_user = cursor.fetchone()
        if selected_user:
            selected_user_id = selected_user['id']
    
    conn.close()
    
    return render_template('messages.html', 
                         current_user_profile_image=current_user_profile_image,
                         selected_user=selected_user,
                         selected_user_id=selected_user_id,
                         selected_group=selected_group,
                         selected_group_id=selected_group_id)

@app.route('/api/conversations', methods=['GET'])
@login_required
def get_conversations():
    """Get all conversations for the current user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all conversations where current user is involved
        cursor.execute('''
            SELECT DISTINCT c.id, c.user1_id, c.user2_id, c.updated_at,
                   CASE 
                       WHEN c.user1_id = ? THEN c.user2_id
                       ELSE c.user1_id
                   END as other_user_id
            FROM conversations c
            WHERE c.user1_id = ? OR c.user2_id = ?
            ORDER BY c.updated_at DESC
        ''', (session['user_id'], session['user_id'], session['user_id']))
        
        conversations_rows = cursor.fetchall()
        
        conversations = []
        for conv in conversations_rows:
            other_user_id = conv['other_user_id']
            
            # Get other user details with privacy settings and last active time
            cursor.execute('''
                SELECT id, username, full_name, profile_image, show_activity, last_active 
                FROM users WHERE id = ?
            ''', (other_user_id,))
            other_user = cursor.fetchone()
            
            # Get last message in conversation
            cursor.execute('''
                SELECT message_text, created_at, sender_id, is_read
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at DESC
                LIMIT 1
            ''', (conv['id'],))
            last_message = cursor.fetchone()
            
            # Get unread message count for this conversation
            cursor.execute('''
                SELECT COUNT(*) as count
                FROM messages
                WHERE conversation_id = ? AND sender_id = ? AND is_read = 0
            ''', (conv['id'], other_user_id))
            unread_count = cursor.fetchone()['count']
            
            if other_user:
                # Check if user is online (active within last 5 minutes)
                is_online = False
                if other_user['last_active']:
                    last_active_time = datetime.fromisoformat(other_user['last_active'])
                    time_diff = datetime.now() - last_active_time
                    is_online = time_diff.total_seconds() < 300  # 5 minutes
                
                conversations.append({
                    'id': conv['id'],
                    'other_user': {
                        'id': other_user['id'],
                        'username': other_user['username'],
                        'full_name': other_user['full_name'],
                        'profile_image': other_user['profile_image'],
                        'show_activity': other_user['show_activity'],
                        'is_online': is_online
                    },
                    'last_message': {
                        'text': last_message['message_text'] if last_message else '',
                        'created_at': last_message['created_at'] if last_message else '',
                        'is_mine': last_message['sender_id'] == session['user_id'] if last_message else False,
                        'is_read': last_message['is_read'] if last_message else False
                    } if last_message else None,
                    'unread_count': unread_count
                })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'conversations': conversations
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/conversation/<int:user_id>', methods=['GET'])
@login_required
def get_or_create_conversation(user_id):
    """Get or create a conversation with a specific user"""
    try:
        if user_id == session['user_id']:
            return jsonify({'success': False, 'message': 'Cannot message yourself'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if user exists
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        # Try to find existing conversation (either direction)
        cursor.execute('''
            SELECT id FROM conversations
            WHERE (user1_id = ? AND user2_id = ?) OR (user1_id = ? AND user2_id = ?)
        ''', (session['user_id'], user_id, user_id, session['user_id']))
        
        conversation = cursor.fetchone()
        
        if conversation:
            conversation_id = conversation['id']
        else:
            # Create new conversation (always put lower user_id first for consistency)
            user1_id = min(session['user_id'], user_id)
            user2_id = max(session['user_id'], user_id)
            
            cursor.execute('''
                INSERT INTO conversations (user1_id, user2_id) VALUES (?, ?)
            ''', (user1_id, user2_id))
            conversation_id = cursor.lastrowid
            conn.commit()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'conversation_id': conversation_id
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/messages/<int:conversation_id>', methods=['GET'])
@login_required
def get_messages(conversation_id):
    """Get all messages in a conversation"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify user is part of this conversation
        cursor.execute('''
            SELECT user1_id, user2_id FROM conversations WHERE id = ?
        ''', (conversation_id,))
        conversation = cursor.fetchone()
        
        if not conversation:
            conn.close()
            return jsonify({'success': False, 'message': 'Conversation not found'}), 404
        
        if session['user_id'] not in [conversation['user1_id'], conversation['user2_id']]:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Get messages with sender info
        cursor.execute('''
            SELECT m.id, m.message_text, m.created_at, m.sender_id, m.is_read,
                   u.username, u.profile_image, u.full_name
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.conversation_id = ?
            ORDER BY m.created_at ASC
        ''', (conversation_id,))
        
        messages_rows = cursor.fetchall()
        
        messages = [{
            'id': msg['id'],
            'text': msg['message_text'],
            'created_at': msg['created_at'],
            'is_mine': msg['sender_id'] == session['user_id'],
            'is_read': msg['is_read'],
            'sender': {
                'id': msg['sender_id'],
                'username': msg['username'],
                'full_name': msg['full_name'],
                'profile_image': msg['profile_image']
            }
        } for msg in messages_rows]
        
        # Mark messages as read (messages sent by other user)
        other_user_id = conversation['user2_id'] if conversation['user1_id'] == session['user_id'] else conversation['user1_id']
        cursor.execute('''
            UPDATE messages 
            SET is_read = 1 
            WHERE conversation_id = ? AND sender_id = ? AND is_read = 0
        ''', (conversation_id, other_user_id))
        conn.commit()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'messages': messages
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/messages/send', methods=['POST'])
@login_required
def send_message():
    """Send a message in a conversation"""
    try:
        data = request.get_json()
        conversation_id = data.get('conversation_id')
        message_text = data.get('message_text', '').strip()
        
        if not conversation_id or not message_text:
            return jsonify({'success': False, 'message': 'Missing required fields'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify user is part of this conversation
        cursor.execute('''
            SELECT user1_id, user2_id FROM conversations WHERE id = ?
        ''', (conversation_id,))
        conversation = cursor.fetchone()
        
        if not conversation:
            conn.close()
            return jsonify({'success': False, 'message': 'Conversation not found'}), 404
        
        if session['user_id'] not in [conversation['user1_id'], conversation['user2_id']]:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Insert message
        cursor.execute('''
            INSERT INTO messages (conversation_id, sender_id, message_text)
            VALUES (?, ?, ?)
        ''', (conversation_id, session['user_id'], message_text))
        
        message_id = cursor.lastrowid
        
        # Update conversation's updated_at timestamp
        cursor.execute('''
            UPDATE conversations SET updated_at = datetime('now', 'localtime')
            WHERE id = ?
        ''', (conversation_id,))
        
        conn.commit()
        
        # Get the created message with user info
        cursor.execute('''
            SELECT m.id, m.message_text, m.created_at, m.sender_id, m.is_read,
                   u.username, u.profile_image, u.full_name
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.id = ?
        ''', (message_id,))
        
        msg = cursor.fetchone()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': {
                'id': msg['id'],
                'text': msg['message_text'],
                'created_at': msg['created_at'],
                'is_mine': msg['sender_id'] == session['user_id'],
                'is_read': msg['is_read'],
                'sender': {
                    'id': msg['sender_id'],
                    'username': msg['username'],
                    'full_name': msg['full_name'],
                    'profile_image': msg['profile_image']
                }
            }
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/messages/delete/<int:message_id>', methods=['DELETE'])
@login_required
def delete_message(message_id):
    """Delete a specific message"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify message exists and belongs to current user
        cursor.execute('''
            SELECT id, sender_id, conversation_id FROM messages WHERE id = ?
        ''', (message_id,))
        message = cursor.fetchone()
        
        if not message:
            conn.close()
            return jsonify({'success': False, 'message': 'Message not found'}), 404
        
        if message['sender_id'] != session['user_id']:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Delete the message
        cursor.execute('DELETE FROM messages WHERE id = ?', (message_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Message deleted successfully'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/conversations/delete/<int:conversation_id>', methods=['DELETE'])
@login_required
def delete_conversation(conversation_id):
    """Delete an entire conversation"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify conversation exists and user is part of it
        cursor.execute('''
            SELECT user1_id, user2_id FROM conversations WHERE id = ?
        ''', (conversation_id,))
        conversation = cursor.fetchone()
        
        if not conversation:
            conn.close()
            return jsonify({'success': False, 'message': 'Conversation not found'}), 404
        
        if session['user_id'] not in [conversation['user1_id'], conversation['user2_id']]:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Delete all messages in the conversation
        cursor.execute('DELETE FROM messages WHERE conversation_id = ?', (conversation_id,))
        
        # Delete the conversation
        cursor.execute('DELETE FROM conversations WHERE id = ?', (conversation_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Conversation deleted successfully'})
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/messages/unread-count', methods=['GET'])
@login_required
def get_unread_messages_count():
    """Get total unread messages count"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all conversations where current user is involved
        cursor.execute('''
            SELECT id FROM conversations
            WHERE user1_id = ? OR user2_id = ?
        ''', (session['user_id'], session['user_id']))
        
        conversations = cursor.fetchall()
        total_unread = 0
        
        for conv in conversations:
            # Get unread messages count (messages not sent by current user)
            cursor.execute('''
                SELECT COUNT(*) as count
                FROM messages
                WHERE conversation_id = ? AND sender_id != ? AND is_read = 0
            ''', (conv['id'], session['user_id']))
            
            count = cursor.fetchone()['count']
            total_unread += count
        
        conn.close()
        
        return jsonify({
            'success': True,
            'unread_count': total_unread
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# ========== GROUP CHAT ROUTES ==========

@app.route('/api/groups/create', methods=['POST'])
@login_required
def create_group():
    """Create a new group chat"""
    try:
        data = request.get_json()
        name = data.get('name', '').strip()
        description = data.get('description', '').strip()
        member_ids = data.get('member_ids', [])
        
        if not name:
            return jsonify({'success': False, 'message': 'Group name is required'}), 400
        
        if len(name) > 100:
            return jsonify({'success': False, 'message': 'Group name must be 100 characters or less'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create the group
        cursor.execute('''
            INSERT INTO groups (name, description, created_by)
            VALUES (?, ?, ?)
        ''', (name, description, session['user_id']))
        
        group_id = cursor.lastrowid
        
        # Add creator as admin
        cursor.execute('''
            INSERT INTO group_members (group_id, user_id, is_admin)
            VALUES (?, ?, 1)
        ''', (group_id, session['user_id']))
        
        # Add other members
        for member_id in member_ids:
            if member_id != session['user_id']:
                try:
                    cursor.execute('''
                        INSERT INTO group_members (group_id, user_id, is_admin)
                        VALUES (?, ?, 0)
                    ''', (group_id, member_id))
                except sqlite3.IntegrityError:
                    # Skip if member already exists
                    pass
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'group_id': group_id,
            'message': 'Group created successfully'
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups', methods=['GET'])
@login_required
def get_groups():
    """Get all groups for the current user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all groups where current user is a member
        cursor.execute('''
            SELECT g.id, g.name, g.description, g.created_by, g.updated_at,
                   u.username as creator_username, u.full_name as creator_name
            FROM groups g
            JOIN group_members gm ON g.id = gm.group_id
            JOIN users u ON g.created_by = u.id
            WHERE gm.user_id = ?
            ORDER BY g.updated_at DESC
        ''', (session['user_id'],))
        
        groups_rows = cursor.fetchall()
        
        groups = []
        for group in groups_rows:
            # Get member count
            cursor.execute('''
                SELECT COUNT(*) as count FROM group_members WHERE group_id = ?
            ''', (group['id'],))
            member_count = cursor.fetchone()['count']
            
            # Get last message
            cursor.execute('''
                SELECT message_text, created_at, sender_id
                FROM messages
                WHERE group_id = ?
                ORDER BY created_at DESC
                LIMIT 1
            ''', (group['id'],))
            last_message = cursor.fetchone()
            
            # Check if user is admin
            cursor.execute('''
                SELECT is_admin FROM group_members 
                WHERE group_id = ? AND user_id = ?
            ''', (group['id'], session['user_id']))
            is_admin = cursor.fetchone()['is_admin']
            
            # Get unread message count for this group
            cursor.execute('''
                SELECT COUNT(*) as count
                FROM messages m
                WHERE m.group_id = ? 
                AND m.sender_id != ?
                AND NOT EXISTS (
                    SELECT 1 FROM group_message_reads gmr 
                    WHERE gmr.message_id = m.id AND gmr.user_id = ?
                )
            ''', (group['id'], session['user_id'], session['user_id']))
            unread_count = cursor.fetchone()['count']
            
            groups.append({
                'id': group['id'],
                'name': group['name'],
                'description': group['description'],
                'created_by': group['created_by'],
                'creator_username': group['creator_username'],
                'creator_name': group['creator_name'],
                'member_count': member_count,
                'is_admin': is_admin,
                'updated_at': group['updated_at'],
                'unread_count': unread_count,
                'last_message': {
                    'text': last_message['message_text'] if last_message else '',
                    'created_at': last_message['created_at'] if last_message else '',
                    'is_mine': last_message['sender_id'] == session['user_id'] if last_message else False
                } if last_message else None
            })
        
        conn.close()
        
        return jsonify({
            'success': True,
            'groups': groups
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups/<int:group_id>/members', methods=['GET'])
@login_required
def get_group_members(group_id):
    """Get all members of a group"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify user is a member of the group
        cursor.execute('''
            SELECT 1 FROM group_members WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Get all members
        cursor.execute('''
            SELECT u.id, u.username, u.full_name, u.profile_image, 
                   gm.is_admin, gm.joined_at
            FROM group_members gm
            JOIN users u ON gm.user_id = u.id
            WHERE gm.group_id = ?
            ORDER BY gm.is_admin DESC, gm.joined_at ASC
        ''', (group_id,))
        
        members_rows = cursor.fetchall()
        
        members = [{
            'id': member['id'],
            'username': member['username'],
            'full_name': member['full_name'],
            'profile_image': member['profile_image'],
            'is_admin': member['is_admin'],
            'joined_at': member['joined_at']
        } for member in members_rows]
        
        conn.close()
        
        return jsonify({
            'success': True,
            'members': members
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups/<int:group_id>/add-member', methods=['POST'])
@login_required
def add_group_member(group_id):
    """Add a member to a group"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'success': False, 'message': 'User ID is required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify current user is an admin of the group
        cursor.execute('''
            SELECT is_admin FROM group_members 
            WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        result = cursor.fetchone()
        if not result or not result['is_admin']:
            conn.close()
            return jsonify({'success': False, 'message': 'Only admins can add members'}), 403
        
        # Check if user exists
        cursor.execute('SELECT id FROM users WHERE id = ?', (user_id,))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        # Add member
        try:
            cursor.execute('''
                INSERT INTO group_members (group_id, user_id, is_admin)
                VALUES (?, ?, 0)
            ''', (group_id, user_id))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({'success': False, 'message': 'User is already a member'}), 400
        
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Member added successfully'
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups/<int:group_id>/remove-member', methods=['POST'])
@login_required
def remove_group_member(group_id):
    """Remove a member from a group"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        
        if not user_id:
            return jsonify({'success': False, 'message': 'User ID is required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify current user is an admin of the group
        cursor.execute('''
            SELECT is_admin FROM group_members 
            WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        result = cursor.fetchone()
        if not result or not result['is_admin']:
            conn.close()
            return jsonify({'success': False, 'message': 'Only admins can remove members'}), 403
        
        # Prevent removing the last admin
        cursor.execute('''
            SELECT COUNT(*) as count FROM group_members 
            WHERE group_id = ? AND is_admin = 1
        ''', (group_id,))
        admin_count = cursor.fetchone()['count']
        
        cursor.execute('''
            SELECT is_admin FROM group_members 
            WHERE group_id = ? AND user_id = ?
        ''', (group_id, user_id))
        member = cursor.fetchone()
        
        if member and member['is_admin'] and admin_count <= 1:
            conn.close()
            return jsonify({'success': False, 'message': 'Cannot remove the last admin'}), 400
        
        # Remove member
        cursor.execute('''
            DELETE FROM group_members WHERE group_id = ? AND user_id = ?
        ''', (group_id, user_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Member removed successfully'
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups/<int:group_id>/leave', methods=['POST'])
@login_required
def leave_group(group_id):
    """Leave a group"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if user is a member
        cursor.execute('''
            SELECT is_admin FROM group_members 
            WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        member = cursor.fetchone()
        if not member:
            conn.close()
            return jsonify({'success': False, 'message': 'You are not a member of this group'}), 400
        
        # Check if user is the last admin
        if member['is_admin']:
            cursor.execute('''
                SELECT COUNT(*) as count FROM group_members 
                WHERE group_id = ? AND is_admin = 1
            ''', (group_id,))
            admin_count = cursor.fetchone()['count']
            
            if admin_count <= 1:
                # Check if there are other members
                cursor.execute('''
                    SELECT COUNT(*) as count FROM group_members WHERE group_id = ?
                ''', (group_id,))
                member_count = cursor.fetchone()['count']
                
                if member_count > 1:
                    conn.close()
                    return jsonify({
                        'success': False, 
                        'message': 'You are the last admin. Please assign another admin before leaving'
                    }), 400
        
        # Remove member
        cursor.execute('''
            DELETE FROM group_members WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        # Check if group is now empty
        cursor.execute('''
            SELECT COUNT(*) as count FROM group_members WHERE group_id = ?
        ''', (group_id,))
        remaining_members = cursor.fetchone()['count']
        
        # If no members left, delete the group
        if remaining_members == 0:
            cursor.execute('DELETE FROM groups WHERE id = ?', (group_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': 'Left group successfully'
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups/<int:group_id>/messages', methods=['GET'])
@login_required
def get_group_messages(group_id):
    """Get all messages in a group"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify user is a member of the group
        cursor.execute('''
            SELECT 1 FROM group_members WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Get messages
        cursor.execute('''
            SELECT m.id, m.message_text, m.created_at, m.sender_id,
                   u.username, u.full_name, u.profile_image
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.group_id = ?
            ORDER BY m.created_at ASC
        ''', (group_id,))
        
        messages_rows = cursor.fetchall()
        
        messages = [{
            'id': msg['id'],
            'text': msg['message_text'],
            'created_at': msg['created_at'],
            'is_mine': msg['sender_id'] == session['user_id'],
            'sender': {
                'id': msg['sender_id'],
                'username': msg['username'],
                'full_name': msg['full_name'],
                'profile_image': msg['profile_image']
            }
        } for msg in messages_rows]
        
        # Mark all messages as read for this user
        for msg in messages_rows:
            if msg['sender_id'] != session['user_id']:
                cursor.execute('''
                    INSERT OR IGNORE INTO group_message_reads (message_id, user_id)
                    VALUES (?, ?)
                ''', (msg['id'], session['user_id']))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'messages': messages
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/groups/<int:group_id>/send', methods=['POST'])
@login_required
def send_group_message(group_id):
    """Send a message in a group"""
    try:
        data = request.get_json()
        message_text = data.get('message_text', '').strip()
        
        if not message_text:
            return jsonify({'success': False, 'message': 'Message cannot be empty'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Verify user is a member of the group
        cursor.execute('''
            SELECT 1 FROM group_members WHERE group_id = ? AND user_id = ?
        ''', (group_id, session['user_id']))
        
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Insert message
        cursor.execute('''
            INSERT INTO messages (group_id, sender_id, message_text)
            VALUES (?, ?, ?)
        ''', (group_id, session['user_id'], message_text))
        
        message_id = cursor.lastrowid
        
        # Update group's updated_at timestamp
        cursor.execute('''
            UPDATE groups SET updated_at = datetime('now', 'localtime')
            WHERE id = ?
        ''', (group_id,))
        
        conn.commit()
        
        # Get the created message with user info
        cursor.execute('''
            SELECT m.id, m.message_text, m.created_at, m.sender_id,
                   u.username, u.full_name, u.profile_image
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE m.id = ?
        ''', (message_id,))
        
        msg = cursor.fetchone()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': {
                'id': msg['id'],
                'text': msg['message_text'],
                'created_at': msg['created_at'],
                'is_mine': msg['sender_id'] == session['user_id'],
                'sender': {
                    'id': msg['sender_id'],
                    'username': msg['username'],
                    'full_name': msg['full_name'],
                    'profile_image': msg['profile_image']
                }
            }
        })
    except sqlite3.Error as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# Jobs routes
@app.route('/jobs')
@login_required
def jobs():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    search = request.args.get('search', '')
    location = request.args.get('location', '')
    job_type = request.args.get('type', '')
    
    query = '''
        SELECT j.*, u.username, u.full_name, u.profile_image,
               (SELECT COUNT(*) FROM job_applications WHERE job_id = j.id) as applications_count,
               EXISTS(SELECT 1 FROM job_applications WHERE job_id = j.id AND user_id = ?) as has_applied
        FROM jobs j
        JOIN users u ON j.user_id = u.id
        WHERE 1=1
    '''
    params = [session['user_id']]
    
    if search:
        query += ' AND (j.job_title LIKE ? OR j.company_name LIKE ? OR j.skills LIKE ?)'
        params.extend([f'%{search}%', f'%{search}%', f'%{search}%'])
    if location:
        query += ' AND j.location LIKE ?'
        params.append(f'%{location}%')
    if job_type:
        query += ' AND j.job_type = ?'
        params.append(job_type)
    
    query += ' ORDER BY j.created_at DESC'
    
    cursor.execute(query, params)
    jobs_raw = cursor.fetchall()
    jobs_list = [dict(j) for j in jobs_raw]
    for job in jobs_list:
        job['profile_image'] = get_profile_image(job['profile_image'], job['username'])
    
    conn.close()
    return render_template('jobs.html', jobs=jobs_list, search=search, location=location, job_type=job_type)

@app.route('/api/jobs/create', methods=['POST'])
@login_required
def create_job():
    data = request.get_json()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO jobs (user_id, company_name, job_title, location, job_type, experience, salary, description, skills)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (session['user_id'], data['company_name'], data['job_title'], data['location'],
          data['job_type'], data.get('experience', ''), data.get('salary', ''),
          data['description'], data.get('skills', '')))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'message': 'Job posted successfully'})

@app.route('/api/jobs/<int:job_id>/apply', methods=['POST'])
@login_required
def apply_job(job_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute('INSERT INTO job_applications (job_id, user_id) VALUES (?, ?)',
                      (job_id, session['user_id']))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Application submitted successfully'})
    except:
        conn.close()
        return jsonify({'success': False, 'message': 'Already applied'}), 400

# ========== SKILLS & ENDORSEMENTS ==========

@app.route('/api/skills/add', methods=['POST'])
@login_required
def add_skill():
    data = request.get_json()
    skill_name = data.get('skill_name', '').strip()
    proficiency = data.get('proficiency', 'intermediate')
    
    if not skill_name:
        return jsonify({'success': False, 'message': 'Skill name required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO skills (user_id, skill_name, proficiency) VALUES (?, ?, ?)',
                      (session['user_id'], skill_name, proficiency))
        skill_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'skill_id': skill_id})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'success': False, 'message': 'Skill already exists'}), 400

@app.route('/api/skills/<int:skill_id>/delete', methods=['DELETE'])
@login_required
def delete_skill(skill_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM skills WHERE id = ? AND user_id = ?', (skill_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/skills/<int:skill_id>/endorse', methods=['POST'])
@login_required
def endorse_skill(skill_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Check if skill exists and get owner
        cursor.execute('SELECT user_id FROM skills WHERE id = ?', (skill_id,))
        skill = cursor.fetchone()
        if not skill:
            conn.close()
            return jsonify({'success': False, 'message': 'Skill not found'}), 404
        
        # Don't allow endorsing own skills
        if skill['user_id'] == session['user_id']:
            conn.close()
            return jsonify({'success': False, 'message': 'Cannot endorse your own skill'}), 400
        
        cursor.execute('INSERT INTO endorsements (skill_id, endorser_id) VALUES (?, ?)',
                      (skill_id, session['user_id']))
        conn.commit()
        cursor.execute('SELECT COUNT(*) as count FROM endorsements WHERE skill_id = ?', (skill_id,))
        count = cursor.fetchone()['count']
        conn.close()
        return jsonify({'success': True, 'count': count})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'success': False, 'message': 'Already endorsed'}), 400

@app.route('/api/skills/<int:skill_id>/unendorse', methods=['POST'])
@login_required
def unendorse_skill(skill_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM endorsements WHERE skill_id = ? AND endorser_id = ?',
                  (skill_id, session['user_id']))
    conn.commit()
    cursor.execute('SELECT COUNT(*) as count FROM endorsements WHERE skill_id = ?', (skill_id,))
    count = cursor.fetchone()['count']
    conn.close()
    return jsonify({'success': True, 'count': count})

@app.route('/api/recommendations/add', methods=['POST'])
@login_required
def add_recommendation():
    data = request.get_json()
    user_id = data.get('user_id')
    text = data.get('text', '').strip()
    relationship = data.get('relationship', '')
    
    if not text or not user_id:
        return jsonify({'success': False}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO recommendations (user_id, recommender_id, recommendation_text, relationship) VALUES (?, ?, ?, ?)',
                  (user_id, session['user_id'], text, relationship))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

# ========== CODE SNIPPETS ==========

@app.route('/snippets')
@login_required
def snippets():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT s.*, u.username, u.full_name, u.profile_image,
               (SELECT COUNT(*) FROM snippet_likes WHERE snippet_id = s.id) as likes_count,
               EXISTS(SELECT 1 FROM snippet_likes WHERE snippet_id = s.id AND user_id = ?) as user_liked
        FROM code_snippets s
        JOIN users u ON s.user_id = u.id
        WHERE s.is_public = 1
        ORDER BY s.created_at DESC
    ''', (session['user_id'],))
    snippets = cursor.fetchall()
    conn.close()
    return render_template('snippets.html', snippets=snippets)

@app.route('/api/snippets/create', methods=['POST'])
@login_required
def create_snippet():
    data = request.get_json()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO code_snippets (user_id, title, description, code, language, is_public) VALUES (?, ?, ?, ?, ?, ?)',
                  (session['user_id'], data['title'], data.get('description'), data['code'], data['language'], data.get('is_public', 1)))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/snippets/<int:snippet_id>/like', methods=['POST'])
@login_required
def like_snippet(snippet_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT user_id FROM code_snippets WHERE id = ?', (snippet_id,))
        snippet = cursor.fetchone()
        snippet_owner_id = snippet['user_id'] if snippet else None
        
        cursor.execute('INSERT INTO snippet_likes (snippet_id, user_id) VALUES (?, ?)',
                      (snippet_id, session['user_id']))
        conn.commit()
        
        if snippet_owner_id and snippet_owner_id != session['user_id']:
            cursor.execute('INSERT INTO notifications (user_id, actor_id, notification_type, post_id) VALUES (?, ?, "snippet_like", ?)',
                          (snippet_owner_id, session['user_id'], snippet_id))
            conn.commit()
        
        cursor.execute('SELECT COUNT(*) as count FROM snippet_likes WHERE snippet_id = ?', (snippet_id,))
        count = cursor.fetchone()['count']
        conn.close()
        return jsonify({'success': True, 'likes_count': count})
    except:
        conn.close()
        return jsonify({'success': False}), 400

@app.route('/api/snippets/<int:snippet_id>/unlike', methods=['POST'])
@login_required
def unlike_snippet(snippet_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM snippet_likes WHERE snippet_id = ? AND user_id = ?',
                  (snippet_id, session['user_id']))
    conn.commit()
    cursor.execute('SELECT COUNT(*) as count FROM snippet_likes WHERE snippet_id = ?', (snippet_id,))
    count = cursor.fetchone()['count']
    conn.close()
    return jsonify({'success': True, 'likes_count': count})

# ========== PROJECT MATCHMAKING ==========

@app.route('/projects')
@login_required
def projects():
    """Display projects page with AI-matched suggestions"""
    from project_matchmaking import find_matching_projects
    matched_projects = find_matching_projects(session['user_id'])
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get user's projects
    cursor.execute('''
        SELECT p.*, u.username, u.full_name,
               (SELECT COUNT(*) FROM project_members WHERE project_id = p.id) as members_count
        FROM projects p
        JOIN users u ON p.created_by = u.id
        JOIN project_members pm ON p.id = pm.project_id
        WHERE pm.user_id = ?
        ORDER BY p.created_at DESC
    ''', (session['user_id'],))
    my_projects = cursor.fetchall()
    
    conn.close()
    return render_template('projects.html', matched_projects=matched_projects, my_projects=my_projects)

@app.route('/projects/create')
@login_required
def create_project_page():
    """Display create project page"""
    return render_template('create_project.html')

@app.route('/api/projects/create', methods=['POST'])
@login_required
def create_project():
    data = request.get_json()
    title = data.get('title', '').strip()
    description = data.get('description', '').strip()
    required_skills = data.get('required_skills', '').strip()
    max_members = data.get('max_members', 5)
    
    if not title or not description:
        return jsonify({'success': False, 'message': 'Title and description required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO projects (title, description, required_skills, created_by, max_members) VALUES (?, ?, ?, ?, ?)',
                  (title, description, required_skills, session['user_id'], max_members))
    project_id = cursor.lastrowid
    
    # Add creator as member
    cursor.execute('INSERT INTO project_members (project_id, user_id, role) VALUES (?, ?, ?)',
                  (project_id, session['user_id'], 'owner'))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'project_id': project_id})

@app.route('/api/projects/<int:project_id>/join', methods=['POST'])
@login_required
def join_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if project is full
    cursor.execute('SELECT max_members, title, created_by, status FROM projects WHERE id = ?', (project_id,))
    project = cursor.fetchone()
    if not project:
        conn.close()
        return jsonify({'success': False, 'message': 'Project not found'}), 404
    
    if project['status'] != 'open':
        conn.close()
        return jsonify({'success': False, 'message': 'Project is not accepting new members'}), 400
    
    cursor.execute('SELECT COUNT(*) as count FROM project_members WHERE project_id = ?', (project_id,))
    current_members = cursor.fetchone()['count']
    
    if current_members >= project['max_members']:
        conn.close()
        return jsonify({'success': False, 'message': 'Project is full'}), 400
    
    try:
        cursor.execute('INSERT INTO project_members (project_id, user_id) VALUES (?, ?)',
                      (project_id, session['user_id']))
        
        # Check if group exists for this project
        cursor.execute('SELECT id FROM groups WHERE id = ?', (project_id,))
        group = cursor.fetchone()
        
        if not group:
            # Create group for project with project creator as admin
            cursor.execute('INSERT INTO groups (id, name, description, created_by) VALUES (?, ?, ?, ?)',
                          (project_id, f"{project['title']} - Team Chat", 'Project team communication', project['created_by']))
            # Add creator as admin
            cursor.execute('INSERT OR IGNORE INTO group_members (group_id, user_id, is_admin) VALUES (?, ?, 1)',
                          (project_id, project['created_by']))
        
        # Add current user to group
        cursor.execute('INSERT OR IGNORE INTO group_members (group_id, user_id, is_admin) VALUES (?, ?, 0)',
                      (project_id, session['user_id']))
        
        # Create notification for project owner
        if project['created_by'] != session['user_id']:
            cursor.execute('INSERT INTO notifications (user_id, actor_id, notification_type, post_id) VALUES (?, ?, "project_join", ?)',
                          (project['created_by'], session['user_id'], project_id))
        
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Successfully joined project'})
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'success': False, 'message': 'Already joined'}), 400

@app.route('/api/projects/<int:project_id>/leave', methods=['POST'])
@login_required
def leave_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM project_members WHERE project_id = ? AND user_id = ?',
                  (project_id, session['user_id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/projects/<int:project_id>/suggestions', methods=['GET'])
@login_required
def get_project_suggestions(project_id):
    from project_matchmaking import suggest_team_members
    suggestions = suggest_team_members(project_id)
    return jsonify({'success': True, 'suggestions': suggestions})

@app.route('/api/projects/<int:project_id>/invite', methods=['POST'])
@login_required
def invite_to_project(project_id):
    data = request.get_json()
    user_id = data.get('user_id')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if requester is project owner
    cursor.execute('SELECT 1 FROM project_members WHERE project_id = ? AND user_id = ? AND role = "owner"',
                  (project_id, session['user_id']))
    if not cursor.fetchone():
        conn.close()
        return jsonify({'success': False, 'message': 'Only owner can invite'}), 403
    
    # Create notification
    cursor.execute('INSERT INTO notifications (user_id, actor_id, notification_type, post_id) VALUES (?, ?, "project_invite", ?)',
                  (user_id, session['user_id'], project_id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/project/<int:project_id>')
@login_required
def project_detail(project_id):
    from project_matchmaking import suggest_team_members
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT p.*, u.username, u.full_name, u.profile_image,
               (SELECT COUNT(*) FROM project_members WHERE project_id = p.id) as members_count,
               EXISTS(SELECT 1 FROM project_members WHERE project_id = p.id AND user_id = ?) as is_member
        FROM projects p
        JOIN users u ON p.created_by = u.id
        WHERE p.id = ?
    ''', (session['user_id'], project_id))
    project = cursor.fetchone()
    
    if not project:
        conn.close()
        flash('Project not found', 'error')
        return redirect(url_for('projects'))
    
    # Get members
    cursor.execute('''
        SELECT u.id, u.username, u.full_name, u.profile_image, pm.role, pm.joined_at
        FROM project_members pm
        JOIN users u ON pm.user_id = u.id
        WHERE pm.project_id = ?
        ORDER BY pm.role DESC, pm.joined_at ASC
    ''', (project_id,))
    members = cursor.fetchall()
    
    # Get suggestions if user is owner
    suggestions = []
    if project['created_by'] == session['user_id']:
        suggestions = suggest_team_members(project_id, 5)
    
    conn.close()
    return render_template('project_detail.html', project=project, members=members, suggestions=suggestions)

@app.route('/api/projects/<int:project_id>/ensure-group', methods=['POST'])
@login_required
def ensure_project_group(project_id):
    """Ensure group exists with all current project members"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Get project details
        cursor.execute('SELECT title, created_by FROM projects WHERE id = ?', (project_id,))
        project = cursor.fetchone()
        if not project:
            conn.close()
            return jsonify({'success': False, 'message': 'Project not found'}), 404
        
        # Check if user is member
        cursor.execute('SELECT 1 FROM project_members WHERE project_id = ? AND user_id = ?', 
                      (project_id, session['user_id']))
        if not cursor.fetchone():
            conn.close()
            return jsonify({'success': False, 'message': 'You are not a member of this project'}), 403
        
        # Check if group exists
        cursor.execute('SELECT id FROM groups WHERE id = ?', (project_id,))
        group = cursor.fetchone()
        
        if not group:
            # Create group
            cursor.execute('INSERT INTO groups (id, name, description, created_by) VALUES (?, ?, ?, ?)',
                          (project_id, f"{project['title']} - Team Chat", 'Project team communication', project['created_by']))
        
        # Get all project members
        cursor.execute('SELECT user_id FROM project_members WHERE project_id = ?', (project_id,))
        members = cursor.fetchall()
        
        # Add all members to group
        for member in members:
            is_admin = 1 if member['user_id'] == project['created_by'] else 0
            cursor.execute('INSERT OR IGNORE INTO group_members (group_id, user_id, is_admin) VALUES (?, ?, ?)',
                          (project_id, member['user_id'], is_admin))
        
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    except Exception as e:
        conn.close()
        return jsonify({'success': False, 'message': str(e)}), 500

# ========== ACHIEVEMENTS ==========

def check_and_award_achievements(user_id):
    """Check and award achievements based on user activity"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # First Post Achievement
    cursor.execute('SELECT COUNT(*) as count FROM posts WHERE user_id = ?', (user_id,))
    post_count = cursor.fetchone()['count']
    if post_count == 1:
        cursor.execute('SELECT COUNT(*) FROM achievements WHERE user_id = ? AND badge_type = ?', (user_id, 'first_post'))
        if cursor.fetchone()[0] == 0:
            cursor.execute('INSERT INTO achievements (user_id, badge_type, badge_name, description) VALUES (?, ?, ?, ?)',
                          (user_id, 'first_post', 'First Post', 'Created your first post'))
    
    # 10 Posts Achievement
    if post_count >= 10:
        cursor.execute('SELECT COUNT(*) FROM achievements WHERE user_id = ? AND badge_type = ?', (user_id, '10_posts'))
        if cursor.fetchone()[0] == 0:
            cursor.execute('INSERT INTO achievements (user_id, badge_type, badge_name, description) VALUES (?, ?, ?, ?)',
                          (user_id, '10_posts', 'Active Contributor', 'Created 10 posts'))
    
    # 10 Connections Achievement
    cursor.execute('SELECT COUNT(*) as count FROM followers WHERE following_id = ?', (user_id,))
    connections = cursor.fetchone()['count']
    if connections >= 10:
        cursor.execute('SELECT COUNT(*) FROM achievements WHERE user_id = ? AND badge_type = ?', (user_id, '10_connections'))
        if cursor.fetchone()[0] == 0:
            cursor.execute('INSERT INTO achievements (user_id, badge_type, badge_name, description) VALUES (?, ?, ?, ?)',
                          (user_id, '10_connections', 'Networker', 'Connected with 10 people'))
    
    conn.commit()
    conn.close()

# Import and register admin routes
from admin_routes import register_admin_routes
register_admin_routes(app)

# ========== STORIES ROUTES ==========

@app.route('/api/stories/create', methods=['POST'])
@login_required
def create_story():
    """Create a new story"""
    try:
        data = request.get_json()
        media_url = data.get('media_url', '').strip()
        media_type = data.get('media_type', 'image')
        caption = data.get('caption', '').strip()
        
        if not media_url and not caption:
            return jsonify({'success': False, 'message': 'Story content required'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Set expiry to 24 hours from now
        expires_at = datetime.now() + timedelta(hours=24)
        
        cursor.execute('''
            INSERT INTO stories (user_id, media_url, media_type, caption, expires_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (session['user_id'], media_url, media_type, caption, expires_at))
        
        story_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'story_id': story_id})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/stories', methods=['GET'])
@login_required
def get_stories():
    """Get all active stories from connections"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Delete expired stories
        cursor.execute('DELETE FROM stories WHERE expires_at < datetime("now", "localtime")')
        conn.commit()
        
        # Get stories from connections and own stories
        cursor.execute('''
            SELECT DISTINCT u.id as user_id, u.username, u.full_name, u.profile_image,
                   COUNT(s.id) as story_count,
                   MAX(s.created_at) as latest_story,
                   (SELECT CASE WHEN media_type = 'text' THEN u.profile_image ELSE media_url END 
                    FROM stories WHERE user_id = u.id AND expires_at > datetime('now', 'localtime') 
                    ORDER BY created_at DESC LIMIT 1) as latest_media,
                   CASE 
                       WHEN u.id = ? THEN (
                           (SELECT COUNT(*) FROM stories WHERE user_id = u.id AND expires_at > datetime('now', 'localtime')) = 
                           (SELECT COUNT(*) FROM story_views sv JOIN stories s2 ON sv.story_id = s2.id 
                            WHERE s2.user_id = u.id AND s2.expires_at > datetime('now', 'localtime') AND sv.viewer_id = ?)
                       )
                       ELSE EXISTS(
                           SELECT 1 FROM story_views sv 
                           WHERE sv.story_id IN (SELECT id FROM stories WHERE user_id = u.id AND expires_at > datetime('now', 'localtime'))
                           AND sv.viewer_id = ?
                       )
                   END as all_viewed
            FROM users u
            INNER JOIN stories s ON u.id = s.user_id
            WHERE s.expires_at > datetime('now', 'localtime')
            AND (u.id = ? OR EXISTS(
                SELECT 1 FROM followers WHERE follower_id = ? AND following_id = u.id
            ))
            GROUP BY u.id
            ORDER BY all_viewed ASC, latest_story DESC
        ''', (session['user_id'], session['user_id'], session['user_id'], session['user_id'], session['user_id']))
        
        users_with_stories = cursor.fetchall()
        
        result = []
        for row in users_with_stories:
            profile_img = get_profile_image(row['profile_image'], row['username'])
            result.append({
                'user_id': row['user_id'],
                'username': row['username'],
                'full_name': row['full_name'],
                'profile_image': profile_img,
                'story_count': row['story_count'],
                'latest_media': row['latest_media'] if row['latest_media'] else profile_img,
                'all_viewed': bool(row['all_viewed']),
                'is_own': row['user_id'] == session['user_id']
            })
        
        conn.close()
        return jsonify({'success': True, 'stories': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/stories/user/<int:user_id>', methods=['GET'])
@login_required
def get_user_stories(user_id):
    """Get all stories from a specific user"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if user is connected or is self
        if user_id != session['user_id']:
            cursor.execute('SELECT 1 FROM followers WHERE follower_id = ? AND following_id = ?',
                          (session['user_id'], user_id))
            if not cursor.fetchone():
                conn.close()
                return jsonify({'success': False, 'message': 'Not connected'}), 403
        
        # Get user info
        cursor.execute('SELECT username, full_name, profile_image FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        
        if not user:
            conn.close()
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        # Get stories
        cursor.execute('''
            SELECT s.id, s.media_url, s.media_type, s.caption, s.created_at,
                   EXISTS(SELECT 1 FROM story_views WHERE story_id = s.id AND viewer_id = ?) as viewed,
                   (SELECT COUNT(*) FROM story_views WHERE story_id = s.id) as view_count
            FROM stories s
            WHERE s.user_id = ? AND s.expires_at > datetime('now', 'localtime')
            ORDER BY s.created_at ASC
        ''', (session['user_id'], user_id))
        
        stories = cursor.fetchall()
        
        result = {
            'user': {
                'id': user_id,
                'username': user['username'],
                'full_name': user['full_name'],
                'profile_image': get_profile_image(user['profile_image'], user['username'])
            },
            'stories': [{
                'id': s['id'],
                'media_url': s['media_url'],
                'media_type': s['media_type'],
                'caption': s['caption'],
                'created_at': s['created_at'],
                'viewed': bool(s['viewed']),
                'view_count': s['view_count']
            } for s in stories]
        }
        
        conn.close()
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/stories/<int:story_id>/view', methods=['POST'])
@login_required
def view_story(story_id):
    """Mark a story as viewed"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if story exists
        cursor.execute('SELECT user_id FROM stories WHERE id = ? AND expires_at > datetime("now", "localtime")', (story_id,))
        story = cursor.fetchone()
        
        if not story:
            conn.close()
            return jsonify({'success': False, 'message': 'Story not found'}), 404
        
        # Mark as viewed (including own stories for border color change)
        cursor.execute('INSERT OR IGNORE INTO story_views (story_id, viewer_id) VALUES (?, ?)',
                      (story_id, session['user_id']))
        conn.commit()
        
        conn.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/stories/<int:story_id>/viewers', methods=['GET'])
@login_required
def get_story_viewers(story_id):
    """Get list of users who viewed a story"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if story belongs to current user
        cursor.execute('SELECT user_id FROM stories WHERE id = ?', (story_id,))
        story = cursor.fetchone()
        
        if not story:
            conn.close()
            return jsonify({'success': False, 'message': 'Story not found'}), 404
        
        if story['user_id'] != session['user_id']:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        # Get viewers (exclude story owner)
        cursor.execute('''
            SELECT u.id, u.username, u.full_name, u.profile_image, sv.viewed_at
            FROM story_views sv
            JOIN users u ON sv.viewer_id = u.id
            WHERE sv.story_id = ? AND sv.viewer_id != ?
            ORDER BY sv.viewed_at DESC
        ''', (story_id, session['user_id']))
        
        viewers = cursor.fetchall()
        
        result = [{
            'id': v['id'],
            'username': v['username'],
            'full_name': v['full_name'],
            'profile_image': get_profile_image(v['profile_image'], v['username']),
            'viewed_at': v['viewed_at']
        } for v in viewers]
        
        conn.close()
        return jsonify({'success': True, 'viewers': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/stories/<int:story_id>/delete', methods=['DELETE'])
@login_required
def delete_story(story_id):
    """Delete a story"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Check if story belongs to current user
        cursor.execute('SELECT user_id FROM stories WHERE id = ?', (story_id,))
        story = cursor.fetchone()
        
        if not story:
            conn.close()
            return jsonify({'success': False, 'message': 'Story not found'}), 404
        
        if story['user_id'] != session['user_id']:
            conn.close()
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        
        cursor.execute('DELETE FROM stories WHERE id = ?', (story_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True)
