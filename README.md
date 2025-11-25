<<<<<<< HEAD
# Secure Login and Signup System

A secure authentication system built with Python Flask and SQLite3.

## Features

- User registration with validation
- Secure password hashing with bcrypt
- Login authentication
- Session management
- Protection against SQL injection
- Input validation and sanitization
- Unit tests for core functionality
- **AI Chatbot Assistant** - Instant help and support for users
- **Instagram-Like Stories** - Share temporary content that disappears after 24 hours

## Project Structure

- `app.py` - Main Flask application with routes and authentication logic
- `users.db` - SQLite3 database (created on first run)
- `templates/` - HTML templates for the web interface
- `static/` - CSS and JavaScript files
- `test_auth.py` - Unit tests for authentication functionality

## Setup and Installation

1. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Configure email settings:
   - Copy `.env.example` to `.env`
   - Update SMTP credentials in `.env` file
   - For Gmail: Enable 2FA and generate App Password at https://myaccount.google.com/apppasswords
   - Example configuration:
     ```
     SMTP_SERVER=smtp.gmail.com
     SMTP_PORT=587
     SMTP_EMAIL=your-email@gmail.com
     SMTP_PASSWORD=your-16-char-app-password
     ```

3. Run the application:
   ```
   python app.py
   ```

4. Access the application at http://localhost:5000

5. Default admin credentials:
   - Username: `admin`
   - Password: `Admin@123`
   - Access admin panel at: http://localhost:5000/admin/login
   - See [ADMIN_FEATURES.md](ADMIN_FEATURES.md) for complete admin documentation

## Running Tests

Run the unit tests with:
```
python -m pytest test_auth.py
```

## Security Features

- Password hashing with bcrypt
- Email verification with OTP (One-Time Password)
- OTP expires in 10 minutes
- Parameterized SQL queries to prevent injection
- Input validation and sanitization
- Session management with secure tokens
- Protection against common web vulnerabilities

## API Documentation

### User Registration

- **Route**: `/signup`
- **Method**: POST
- **Parameters**:
  - `full_name`: Minimum 2 characters
  - `username`: Alphanumeric, 3-20 characters
  - `email`: Valid email format
  - `password`: Minimum 8 characters with at least one number, one uppercase letter, and one special character
- **Flow**: Sends OTP to email → Redirects to `/verify-otp`

### OTP Verification

- **Route**: `/verify-otp`
- **Method**: POST
- **Parameters**:
  - `otp`: 6-digit code sent to email
- **Features**: 
  - OTP expires in 10 minutes
  - Resend OTP functionality
  - Account created only after successful verification

### User Login

- **Route**: `/login`
- **Method**: POST
- **Parameters**:
  - `username`: Username or email
  - `password`: User's password

### User Logout

- **Route**: `/logout`
- **Method**: GET

### User Profile

- **Route**: `/profile`
- **Method**: GET
- **Authentication**: Requires user to be logged in

## Performance Optimizations

- **Database Connection Pooling**: Efficient SQLite connection management
- **Throttled Activity Updates**: User activity status updates every 60 seconds (reduced from every request)
- **Optimized Queries**: Indexed database queries for faster lookups
- **Minimal Dependencies**: Only essential packages for reduced overhead
- **Lazy Loading**: Profile images and assets loaded on demand
- **Session Management**: Efficient session handling with secure tokens

## AI Chatbot Assistant

CodeVerse includes an intelligent chatbot assistant to help users navigate the platform:

- **Instant Help**: Available on all pages via floating chat button
- **Smart Responses**: Answers questions about posts, connections, messaging, projects, jobs, and more
- **Quick Replies**: Suggested actions for common tasks
- **Natural Language**: Understands various ways of asking questions
- **Zero Latency**: Client-side processing for instant responses

For detailed chatbot documentation, see [CHATBOT_README.md](CHATBOT_README.md)

### Using the Chatbot:
1. Click the blue chat icon in the bottom-right corner
2. Ask questions or click quick reply buttons
3. Get instant, helpful responses
4. Follow suggested actions to complete tasks

### Example Queries:
- "How to create a post?"
- "How do I connect with users?"
- "How to send a message?"
- "Change my password"
- "What are projects?"
- "How to create a story?"

**Test the chatbot**: Open `test_chatbot.html` in your browser

## Instagram-Like Stories Feature

CodeVerse now includes a fully functional stories feature similar to Instagram:

### Story Features:
- **Create Stories**: Upload photos or videos with optional captions
- **24-Hour Expiry**: Stories automatically disappear after 24 hours
- **Story Viewer**: Full-screen immersive viewer with auto-advance
- **View Tracking**: See who viewed your stories
- **Navigation**: Swipe, click, or use keyboard arrows to navigate
- **Privacy**: Only connections can see your stories
- **Visual Indicators**: 
  - Colorful gradient border for unviewed stories
  - Gray border for viewed stories
  - Blue border for your own story

### Using Stories:
1. Click the "+" button on your story circle to create a story
2. Upload a photo or video
3. Add an optional caption
4. Click "Post Story"
5. View stories by clicking on story circles
6. See viewers by opening your own story

For detailed documentation, see [STORIES_FEATURE.md](STORIES_FEATURE.md)
=======
# CodeVerse
Social Media Platform for Programmers
>>>>>>> 862e96389495942db6e724d11bf667f0de437d46
