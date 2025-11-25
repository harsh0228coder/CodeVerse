# Instagram-Like Stories Feature

## Overview
CodeVerse now includes a fully functional Instagram-like stories feature that allows users to share temporary content that disappears after 24 hours.

## Features

### 1. **Story Creation**
- Upload photos or videos
- Add captions to stories
- Stories automatically expire after 24 hours
- Simple and intuitive upload interface

### 2. **Story Viewing**
- View stories from connections in a horizontal scrollable list
- Story circles with gradient borders (Instagram-style)
- Unviewed stories have colorful gradient borders
- Viewed stories have gray borders
- Your own story has a blue gradient border with a "+" button

### 3. **Story Viewer**
- Full-screen immersive story viewer
- Auto-advance to next story after 5 seconds
- Progress bars showing story position
- Swipe/click navigation between stories
- Keyboard navigation (Arrow keys, Escape)
- Display user info and timestamp
- Show captions if added

### 4. **Story Interactions**
- View count for your own stories
- See who viewed your stories
- Delete your own stories
- Auto-mark stories as viewed

### 5. **Privacy & Visibility**
- Only connections can see your stories
- Stories from connections appear in your feed
- Your own story always appears first

## Technical Implementation

### Database Tables

#### `stories` Table
```sql
- id: Primary key
- user_id: Foreign key to users
- media_url: URL/path to media file
- media_type: 'image' or 'video'
- caption: Optional text caption
- created_at: Timestamp
- expires_at: Expiry timestamp (24 hours from creation)
```

#### `story_views` Table
```sql
- id: Primary key
- story_id: Foreign key to stories
- viewer_id: Foreign key to users
- viewed_at: Timestamp
- UNIQUE constraint on (story_id, viewer_id)
```

### API Endpoints

#### POST `/api/stories/create`
Create a new story
- **Body**: `{ media_url, media_type, caption }`
- **Returns**: `{ success, story_id }`

#### GET `/api/stories`
Get all active stories from connections
- **Returns**: `{ success, stories: [{ user_id, username, profile_image, story_count, all_viewed }] }`

#### GET `/api/stories/user/<user_id>`
Get all stories from a specific user
- **Returns**: `{ success, data: { user, stories } }`

#### POST `/api/stories/<story_id>/view`
Mark a story as viewed
- **Returns**: `{ success }`

#### GET `/api/stories/<story_id>/viewers`
Get list of users who viewed a story (owner only)
- **Returns**: `{ success, viewers: [{ id, username, profile_image, viewed_at }] }`

#### DELETE `/api/stories/<story_id>/delete`
Delete a story (owner only)
- **Returns**: `{ success }`

### Frontend Components

#### Story Circles (`stories.css`)
- Horizontal scrollable container
- Circular avatars with gradient borders
- Username labels
- Add story button for own story

#### Story Viewer (`stories.js`)
- Full-screen modal overlay
- Progress bars for multiple stories
- Auto-advance timer
- Navigation controls
- Keyboard shortcuts

#### Create Story Modal
- File upload interface
- Image/video preview
- Caption input
- Post button

## Usage

### Creating a Story
1. Click the "+" button on your story circle (or click your story circle if you have no active stories)
2. Select a photo or video from your device
3. Optionally add a caption
4. Click "Post Story"

### Viewing Stories
1. Click on any story circle in the horizontal list
2. Stories will play automatically
3. Click left/right arrows or use keyboard arrows to navigate
4. Press Escape to close the viewer

### Managing Your Stories
1. Open your own story
2. Click the viewers icon to see who viewed
3. Click the delete icon to remove a story

## Auto-Cleanup

Stories are automatically deleted when:
- They expire (24 hours after creation)
- User manually deletes them
- The cleanup runs when loading stories

## Responsive Design

The stories feature is fully responsive:
- Mobile: Full-screen viewer, touch-friendly controls
- Tablet: Optimized layout
- Desktop: Centered viewer with navigation buttons

## Browser Compatibility

- Chrome/Edge: Full support
- Firefox: Full support
- Safari: Full support
- Mobile browsers: Full support

## Future Enhancements

Potential features to add:
- Story replies/reactions
- Story highlights (save stories permanently)
- Story mentions (@username)
- Story polls and questions
- Story music/stickers
- Story filters and effects
- Story analytics (reach, engagement)
- Story sharing to other platforms

## File Structure

```
static/
├── stories.css          # Styles for stories UI
├── stories.js           # Stories functionality
└── uploads/
    └── stories/         # Story media files

templates/
└── index.html           # Stories integrated in home page

app.py                   # Backend API routes
```

## Notes

- Stories use data URLs for demo purposes. In production, integrate with cloud storage (AWS S3, Cloudinary, etc.)
- Video stories are supported but may need additional optimization for large files
- Consider implementing CDN for faster media delivery
- Add rate limiting to prevent spam
- Implement content moderation for uploaded media

## Security Considerations

- Validate file types and sizes
- Sanitize captions to prevent XSS
- Check user permissions before showing stories
- Implement CSRF protection
- Rate limit story creation
- Scan uploaded media for malicious content

## Performance Tips

- Lazy load story media
- Compress images before upload
- Use video thumbnails for preview
- Cache story data on client side
- Implement pagination for large story lists
- Use CDN for media delivery
