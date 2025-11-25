# Deploy CodeVerse to Render

## Prerequisites
- GitHub account
- Render account (free at render.com)

## Deployment Steps

### 1. Push Code to GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin YOUR_GITHUB_REPO_URL
git push -u origin main
```

### 2. Create Render Services (Auto-configured!)
1. Go to https://render.com and sign in
2. Click "New +" → "Blueprint"
3. Connect your GitHub repository
4. Render will detect `render.yaml` and create:
   - PostgreSQL database (free tier)
   - Web service (free tier)
   - Automatic connection between them

### 3. Add Environment Variables
In Render dashboard, add only these (others are auto-configured):
- `SMTP_SERVER` = smtp.gmail.com
- `SMTP_PORT` = 587
- `SMTP_EMAIL` = your-email@gmail.com
- `SMTP_PASSWORD` = your-app-password

### 4. Deploy
Click "Apply" - Render will automatically:
- Create PostgreSQL database
- Deploy your app
- Connect everything

## Important Notes

### Database Persistence
✅ **PostgreSQL is now configured!**
- Your data will persist across deployments
- Render will automatically create and connect the database
- Local development still uses SQLite (no setup needed)

### File Uploads
- Uploaded files (profile images, stories) are ephemeral on free tier
- Consider using cloud storage (AWS S3, Cloudinary) for production

### Custom Domain (Optional)
- Go to Settings → Custom Domain
- Add your domain and configure DNS

## Troubleshooting

### Build Fails
- Check Python version compatibility
- Verify all dependencies in requirements.txt

### App Crashes
- Check Render logs: Dashboard → Logs
- Verify environment variables are set

### Database Issues
- Database resets on redeploy (expected with SQLite)
- Migrate to PostgreSQL for persistence

## Monitoring
- View logs: Render Dashboard → Your Service → Logs
- Monitor metrics: Dashboard → Metrics tab
