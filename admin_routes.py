from flask import render_template, request, redirect, url_for, session, flash, jsonify, send_file
import sqlite3
import bcrypt
from functools import wraps
from datetime import datetime, timedelta
import json
import os
import shutil
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()

DATABASE = 'users.db'

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def register_admin_routes(app):
    
    @app.route('/admin/login', methods=['GET', 'POST'])
    def admin_login():
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            
            if not username or not password:
                flash('Please enter both username and password', 'error')
                return render_template('admin/login.html')
            
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM admins WHERE username = ? OR email = ?', (username, username))
            admin = cursor.fetchone()
            
            if admin:
                password_hash = admin['password_hash']
                if isinstance(password_hash, str):
                    password_hash = password_hash.encode('utf-8')
                
                if bcrypt.checkpw(password.encode('utf-8'), password_hash):
                    session['admin_id'] = admin['id']
                    session['admin_username'] = admin['username']
                    conn.close()
                    flash('Admin logged in successfully!', 'success')
                    return redirect(url_for('admin_dashboard'))
            
            conn.close()
            flash('Invalid credentials', 'error')
            return render_template('admin/login.html')
        
        return render_template('admin/login.html')
    
    @app.route('/admin/logout')
    def admin_logout():
        session.pop('admin_id', None)
        session.pop('admin_username', None)
        flash('Admin logged out', 'info')
        return redirect(url_for('admin_login'))
    
    @app.route('/admin/dashboard')
    @admin_required
    def admin_dashboard():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get statistics
        cursor.execute('SELECT COUNT(*) as count FROM users')
        total_users = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM posts')
        total_posts = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM comments')
        total_comments = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM users WHERE DATE(created_at) = DATE("now", "localtime")')
        new_users_today = cursor.fetchone()['count']
        
        # Get recent users
        cursor.execute('''
            SELECT id, full_name, username, email, created_at, is_verified
            FROM users ORDER BY created_at DESC LIMIT 10
        ''')
        recent_users = cursor.fetchall()
        
        # Get recent posts
        cursor.execute('''
            SELECT p.id, p.content, p.created_at, u.username, u.full_name
            FROM posts p
            JOIN users u ON p.user_id = u.id
            ORDER BY p.created_at DESC LIMIT 10
        ''')
        recent_posts = cursor.fetchall()
        
        conn.close()
        
        return render_template('admin/dashboard.html',
                             total_users=total_users,
                             total_posts=total_posts,
                             total_comments=total_comments,
                             new_users_today=new_users_today,
                             recent_users=recent_users,
                             recent_posts=recent_posts)
    
    @app.route('/admin/users')
    @admin_required
    def admin_users():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        search = request.args.get('search', '')
        if search:
            cursor.execute('''
                SELECT id, full_name, username, email, created_at, is_verified
                FROM users
                WHERE username LIKE ? OR email LIKE ? OR full_name LIKE ?
                ORDER BY created_at DESC
            ''', (f'%{search}%', f'%{search}%', f'%{search}%'))
        else:
            cursor.execute('''
                SELECT id, full_name, username, email, created_at, is_verified
                FROM users ORDER BY created_at DESC
            ''')
        
        users = cursor.fetchall()
        conn.close()
        
        return render_template('admin/users.html', users=users, search=search)
    
    @app.route('/admin/users/<int:user_id>/delete', methods=['POST'])
    @admin_required
    def admin_delete_user(user_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT username FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        if user:
            log_action(cursor, session['admin_id'], 'delete_user', f'Deleted user: {user["username"]} (ID: {user_id})')
        conn.commit()
        conn.close()
        flash('User deleted successfully', 'success')
        return redirect(url_for('admin_users'))
    
    @app.route('/admin/posts')
    @admin_required
    def admin_posts():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT p.id, p.content, p.created_at, u.username, u.full_name,
                   (SELECT COUNT(*) FROM post_likes WHERE post_id = p.id) as likes_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comments_count
            FROM posts p
            JOIN users u ON p.user_id = u.id
            ORDER BY p.created_at DESC
        ''')
        posts = cursor.fetchall()
        conn.close()
        
        return render_template('admin/posts.html', posts=posts)
    
    @app.route('/admin/posts/<int:post_id>/delete', methods=['POST'])
    @admin_required
    def admin_delete_post(post_id):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT content FROM posts WHERE id = ?', (post_id,))
        post = cursor.fetchone()
        cursor.execute('DELETE FROM posts WHERE id = ?', (post_id,))
        if post:
            content_preview = post['content'][:50] if post['content'] else 'N/A'
            log_action(cursor, session['admin_id'], 'delete_post', f'Deleted post ID: {post_id} - "{content_preview}..."')
        conn.commit()
        conn.close()
        flash('Post deleted successfully', 'success')
        return redirect(url_for('admin_posts'))
    
    @app.route('/admin/api/stats')
    @admin_required
    def admin_api_stats():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get daily user registrations for last 7 days
        cursor.execute('''
            SELECT DATE(created_at) as date, COUNT(*) as count
            FROM users
            WHERE created_at >= DATE('now', '-7 days')
            GROUP BY DATE(created_at)
            ORDER BY date
        ''')
        user_stats = cursor.fetchall()
        
        # Get daily posts for last 7 days
        cursor.execute('''
            SELECT DATE(created_at) as date, COUNT(*) as count
            FROM posts
            WHERE created_at >= DATE('now', '-7 days')
            GROUP BY DATE(created_at)
            ORDER BY date
        ''')
        post_stats = cursor.fetchall()
        
        conn.close()
        
        return jsonify({
            'user_stats': [dict(row) for row in user_stats],
            'post_stats': [dict(row) for row in post_stats]
        })
    
    @app.route('/admin/settings', methods=['GET', 'POST'])
    @admin_required
    def admin_settings():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create settings table if not exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS site_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
            )
        ''')
        
        if request.method == 'POST':
            settings = {
                'site_name': request.form.get('site_name', 'CodeVerse'),
                'maintenance_mode': request.form.get('maintenance_mode', '0'),
                'allow_registration': request.form.get('allow_registration', '1'),
                'max_post_length': request.form.get('max_post_length', '5000'),
                'require_email_verification': request.form.get('require_email_verification', '1')
            }
            
            for key, value in settings.items():
                cursor.execute('''
                    INSERT OR REPLACE INTO site_settings (key, value, updated_at)
                    VALUES (?, ?, datetime('now', 'localtime'))
                ''', (key, value))
            
            conn.commit()
            flash('Settings updated successfully', 'success')
        
        # Get current settings
        cursor.execute('SELECT key, value FROM site_settings')
        settings_rows = cursor.fetchall()
        settings = {row['key']: row['value'] for row in settings_rows}
        
        conn.close()
        return render_template('admin/settings.html', settings=settings)
    
    @app.route('/admin/logs')
    @admin_required
    def admin_logs():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create logs table if not exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (admin_id) REFERENCES admins (id)
            )
        ''')
        
        cursor.execute('''
            SELECT l.*, a.username as admin_username
            FROM admin_logs l
            JOIN admins a ON l.admin_id = a.id
            ORDER BY l.created_at DESC
            LIMIT 100
        ''')
        logs = cursor.fetchall()
        
        conn.close()
        return render_template('admin/logs.html', logs=logs)
    
    @app.route('/admin/users/bulk-action', methods=['POST'])
    @admin_required
    def admin_bulk_action():
        action = request.form.get('action')
        user_ids = request.form.getlist('user_ids[]')
        
        if not user_ids:
            flash('No users selected', 'error')
            return redirect(url_for('admin_users'))
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if action == 'delete':
            placeholders = ','.join('?' * len(user_ids))
            cursor.execute(f'DELETE FROM users WHERE id IN ({placeholders})', user_ids)
            log_action(cursor, session['admin_id'], 'bulk_delete_users', f'Deleted {len(user_ids)} users')
            flash(f'{len(user_ids)} users deleted', 'success')
        elif action == 'verify':
            placeholders = ','.join('?' * len(user_ids))
            cursor.execute(f'UPDATE users SET is_verified = 1 WHERE id IN ({placeholders})', user_ids)
            log_action(cursor, session['admin_id'], 'bulk_verify_users', f'Verified {len(user_ids)} users')
            flash(f'{len(user_ids)} users verified', 'success')
        
        conn.commit()
        conn.close()
        return redirect(url_for('admin_users'))
    
    @app.route('/admin/analytics')
    @admin_required
    def admin_analytics():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # User growth (last 30 days)
        cursor.execute('''
            SELECT DATE(created_at) as date, COUNT(*) as count
            FROM users
            WHERE created_at >= DATE('now', '-30 days')
            GROUP BY DATE(created_at)
            ORDER BY date
        ''')
        user_growth = [dict(row) for row in cursor.fetchall()]
        
        # Post activity (last 30 days)
        cursor.execute('''
            SELECT DATE(created_at) as date, COUNT(*) as count
            FROM posts
            WHERE created_at >= DATE('now', '-30 days')
            GROUP BY DATE(created_at)
            ORDER BY date
        ''')
        post_activity = [dict(row) for row in cursor.fetchall()]
        
        # Top users by posts
        cursor.execute('''
            SELECT u.username, u.full_name, COUNT(p.id) as post_count
            FROM users u
            LEFT JOIN posts p ON u.id = p.user_id
            GROUP BY u.id
            ORDER BY post_count DESC
            LIMIT 10
        ''')
        top_users = [dict(row) for row in cursor.fetchall()]
        
        # Engagement stats
        cursor.execute('SELECT COUNT(*) as count FROM post_likes')
        total_likes = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM comments')
        total_comments = cursor.fetchone()['count']
        
        cursor.execute('SELECT COUNT(*) as count FROM followers')
        total_connections = cursor.fetchone()['count']
        
        conn.close()
        
        return render_template('admin/analytics.html',
                             user_growth=json.dumps(user_growth),
                             post_activity=json.dumps(post_activity),
                             top_users=top_users,
                             total_likes=total_likes,
                             total_comments=total_comments,
                             total_connections=total_connections)
    
    @app.route('/admin/broadcast', methods=['GET', 'POST'])
    @admin_required
    def admin_broadcast():
        if request.method == 'POST':
            subject = request.form.get('subject')
            message = request.form.get('message')
            target = request.form.get('target', 'all')
            
            conn = get_db_connection()
            cursor = conn.cursor()
            
            if target == 'all':
                cursor.execute('SELECT email, full_name FROM users')
            elif target == 'verified':
                cursor.execute('SELECT email, full_name FROM users WHERE is_verified = 1')
            elif target == 'unverified':
                cursor.execute('SELECT email, full_name FROM users WHERE is_verified = 0')
            
            users = cursor.fetchall()
            
            # Send emails
            success_count = 0
            for user in users:
                if send_broadcast_email(user['email'], user['full_name'], subject, message):
                    success_count += 1
            
            # Log the broadcast
            log_action(cursor, session['admin_id'], 'email_broadcast', 
                      f'Sent to {success_count}/{len(users)} users: {subject}')
            conn.commit()
            conn.close()
            
            if success_count > 0:
                flash(f'Broadcast sent to {success_count} users successfully', 'success')
            else:
                flash('Failed to send broadcast. Check SMTP configuration.', 'error')
            return redirect(url_for('admin_broadcast'))
        
        return render_template('admin/broadcast.html')
    
    @app.route('/admin/backup')
    @admin_required
    def admin_backup():
        try:
            backup_dir = 'backups'
            os.makedirs(backup_dir, exist_ok=True)
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_file = f'{backup_dir}/backup_{timestamp}.db'
            
            shutil.copy2(DATABASE, backup_file)
            
            conn = get_db_connection()
            cursor = conn.cursor()
            log_action(cursor, session['admin_id'], 'database_backup', f'Created backup: {backup_file}')
            conn.commit()
            conn.close()
            
            return send_file(backup_file, as_attachment=True)
        except Exception as e:
            flash(f'Backup failed: {str(e)}', 'error')
            return redirect(url_for('admin_dashboard'))
    
    @app.route('/admin/reports')
    @admin_required
    def admin_reports():
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Create reports table if not exists
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS content_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter_id INTEGER NOT NULL,
                content_type TEXT NOT NULL,
                content_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (reporter_id) REFERENCES users (id)
            )
        ''')
        
        cursor.execute('''
            SELECT r.*, u.username as reporter_username
            FROM content_reports r
            JOIN users u ON r.reporter_id = u.id
            WHERE r.status = 'pending'
            ORDER BY r.created_at DESC
        ''')
        reports = cursor.fetchall()
        
        conn.close()
        return render_template('admin/reports.html', reports=reports)
    
    @app.route('/admin/reports/<int:report_id>/resolve', methods=['POST'])
    @admin_required
    def resolve_report(report_id):
        action = request.form.get('action')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('UPDATE content_reports SET status = ? WHERE id = ?', (action, report_id))
        log_action(cursor, session['admin_id'], 'resolve_report', f'Report {report_id} marked as {action}')
        
        conn.commit()
        conn.close()
        
        flash('Report resolved', 'success')
        return redirect(url_for('admin_reports'))

def get_smtp_config():
    """Get SMTP configuration from environment"""
    return {
        'server': os.getenv('SMTP_SERVER', 'smtp.gmail.com'),
        'port': int(os.getenv('SMTP_PORT', 587)),
        'email': os.getenv('SMTP_EMAIL'),
        'password': os.getenv('SMTP_PASSWORD')
    }

def send_email(to_email, subject, html_body):
    """Send email using SMTP configuration from .env"""
    try:
        config = get_smtp_config()
        if not config['email'] or not config['password']:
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

def send_broadcast_email(email, full_name, subject, message):
    """Send broadcast email to user"""
    html_body = f"""
    <html>
    <body style="font-family: Arial, sans-serif; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: white; border-radius: 10px; padding: 30px;">
            <h2 style="color: #667eea;">Hello {full_name},</h2>
            <div style="margin: 20px 0; line-height: 1.6; color: #333;">
                {message.replace(chr(10), '<br>')}
            </div>
            <hr style="border: none; border-top: 1px solid #ddd; margin: 30px 0;">
            <p style="color: #999; font-size: 12px; text-align: center;">© 2024 CodeVerse. All rights reserved.</p>
        </div>
    </body>
    </html>
    """
    return send_email(email, subject, html_body)

def log_action(cursor, admin_id, action, details):
    """Helper function to log admin actions"""
    cursor.execute('''
        INSERT INTO admin_logs (admin_id, action, details)
        VALUES (?, ?, ?)
    ''', (admin_id, action, details))
