# Admin Panel Features - CodeVerse

## Overview
Comprehensive admin panel for managing the CodeVerse platform with advanced features for monitoring, moderation, and system configuration.

## Access
- **URL**: `http://localhost:5000/admin/login`
- **Default Credentials**:
  - Username: `admin`
  - Password: `Admin@123`

## Features

### 1. Dashboard
**Route**: `/admin/dashboard`

Quick overview of platform statistics:
- Total users, posts, comments
- New users today
- Recent user registrations
- Recent posts
- Quick action buttons for all admin features

### 2. User Management
**Route**: `/admin/users`

Features:
- View all registered users
- Search users by username, email, or name
- Bulk actions:
  - Delete multiple users
  - Verify multiple users
- Individual user actions:
  - Delete user account
- View user verification status
- See registration dates

### 3. Post Management
**Route**: `/admin/posts`

Features:
- View all posts with engagement metrics
- See likes and comments count
- Delete inappropriate posts
- View post author information
- Content preview with truncation

### 4. Analytics Dashboard
**Route**: `/admin/analytics`

Comprehensive insights:
- User growth chart (last 30 days)
- Post activity chart (last 30 days)
- Total engagement metrics:
  - Total likes
  - Total comments
  - Total connections
- Top users by post count
- Interactive charts using Chart.js

### 5. System Settings
**Route**: `/admin/settings`

Configure platform settings:
- Site name
- Maintenance mode toggle
- Allow/disable new registrations
- Email verification requirement
- Maximum post length limit

### 6. Activity Logs
**Route**: `/admin/logs`

Track all admin actions:
- View last 100 admin activities
- See who performed each action
- Detailed action descriptions
- Timestamps for all activities
- Color-coded action types (create, update, delete)

### 7. Content Reports
**Route**: `/admin/reports`

Moderation system:
- View pending content reports
- See reporter information
- Content type and ID
- Report reasons
- Actions:
  - Resolve report
  - Dismiss report

### 8. Email Broadcast
**Route**: `/admin/broadcast`

Send announcements:
- Target specific user groups:
  - All users
  - Verified users only
  - Unverified users only
- Custom subject and message
- Bulk email sending
- Activity logging

### 9. Database Backup
**Route**: `/admin/backup`

Data protection:
- One-click database backup
- Automatic timestamp naming
- Download backup file
- Stored in `/backups` directory
- Logged in activity logs

## Security Features

1. **Admin Authentication**
   - Separate admin login system
   - Session-based authentication
   - Admin-only route protection

2. **Activity Logging**
   - All admin actions are logged
   - Audit trail for accountability
   - Timestamps and details recorded

3. **Confirmation Dialogs**
   - Destructive actions require confirmation
   - Bulk actions have safety checks
   - Prevent accidental deletions

## Database Tables

### Admin Tables
- `admins` - Admin user accounts
- `admin_logs` - Activity tracking
- `site_settings` - System configuration
- `content_reports` - User-reported content

## API Endpoints

### Statistics
- `GET /admin/api/stats` - Get user and post statistics

## Usage Tips

1. **Regular Backups**: Use the backup feature regularly to protect data
2. **Monitor Logs**: Check activity logs to track admin actions
3. **Review Reports**: Regularly check content reports for moderation
4. **Analytics**: Use analytics to understand platform growth
5. **Bulk Actions**: Use bulk operations for efficient user management

## Customization

### Adding New Settings
Edit `/admin/settings` route in `admin_routes.py`:
```python
settings = {
    'your_setting': request.form.get('your_setting', 'default_value')
}
```

### Adding New Log Types
Use the `log_action()` helper:
```python
log_action(cursor, admin_id, 'action_type', 'description')
```

## Troubleshooting

### Cannot Access Admin Panel
- Verify admin credentials
- Check if admin account exists in database
- Ensure session is active

### Backup Fails
- Check write permissions for `/backups` directory
- Ensure sufficient disk space
- Verify database file is not locked

### Email Broadcast Not Working
- Verify SMTP settings in `.env`
- Check email credentials
- Test with small user group first

## Future Enhancements

Potential additions:
- Role-based admin permissions
- Advanced analytics with filters
- Scheduled email campaigns
- Automated backup scheduling
- User activity monitoring
- IP blocking/whitelisting
- Content filtering rules
- API rate limiting controls

## Support

For issues or questions:
- Check activity logs for errors
- Review database integrity
- Verify configuration settings
- Contact system administrator
