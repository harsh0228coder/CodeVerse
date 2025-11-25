// Like functionality
function toggleLike(element) {
    element.classList.toggle('liked');
    element.classList.toggle('fas');
    element.classList.toggle('far');
    
    const likesCount = element.closest('.post').querySelector('.likes-count');
    const currentLikes = parseInt(likesCount.textContent);
    
    if (element.classList.contains('liked')) {
        likesCount.textContent = `${currentLikes + 1} likes`;
    } else {
        likesCount.textContent = `${currentLikes - 1} likes`;
    }
}

// Old follow functionality (replaced by API-based system)
// This function is kept for backward compatibility with old pages
function followUserOld(button) {
    if (button.textContent === 'Follow') {
        button.textContent = 'Following';
        button.style.color = '#8e8e8e';
    } else {
        button.textContent = 'Follow';
        button.style.color = '#0095f6';
    }
}

// Note: The real followUser() function is defined in users.html
// and uses the API endpoints /api/follow and /api/unfollow

// Story viewing
function viewStory(username) {
    alert(`Viewing ${username}'s story`);
}

// Create post modal
document.getElementById('createPost').addEventListener('click', function() {
    document.getElementById('createModal').style.display = 'block';
});

function closeModal() {
    document.getElementById('createModal').style.display = 'none';
    document.getElementById('postPreview').style.display = 'none';
    document.querySelector('.upload-area').style.display = 'flex';
    document.getElementById('previewImg').src = '';
    document.getElementById('captionInput').value = '';
}

// Image preview
function previewImage(input) {
    if (input.files && input.files[0]) {
        const reader = new FileReader();
        reader.onload = function(e) {
            document.getElementById('previewImg').src = e.target.result;
            document.querySelector('.upload-area').style.display = 'none';
            document.getElementById('postPreview').style.display = 'block';
        };
        reader.readAsDataURL(input.files[0]);
    }
}

// Share post
function sharePost() {
    const caption = document.getElementById('captionInput').value;
    const imageUrl = document.getElementById('previewImg').src;
    
    if (imageUrl) {
        // Create new post element
        const newPost = createPostElement(imageUrl, caption);
        
        // Add to feed
        const feed = document.getElementById('feed');
        feed.insertBefore(newPost, feed.firstChild);
        
        // Close modal
        closeModal();
        
        // Show success message
        showNotification('Post shared successfully!');
    }
}

// Create post element
function createPostElement(imageUrl, caption) {
    const post = document.createElement('div');
    post.className = 'post';
    post.innerHTML = `
        <div class="post-header">
            <img src="https://images.unsplash.com/photo-1472099645785-5658abf4ff4e?w=32&h=32&fit=crop&crop=face" alt="You">
            <div class="post-info">
                <span class="username">john_dev</span>
                <span class="location">Just now</span>
            </div>
            <i class="fas fa-ellipsis-h"></i>
        </div>
        <img src="${imageUrl}" alt="Post" class="post-image">
        <div class="post-actions">
            <div class="left-actions">
                <i class="far fa-heart like-btn" onclick="toggleLike(this)"></i>
                <i class="far fa-comment"></i>
                <i class="far fa-paper-plane"></i>
            </div>
            <i class="far fa-bookmark"></i>
        </div>
        <div class="post-likes">
            <span class="likes-count">0 likes</span>
        </div>
        <div class="post-caption">
            <span class="username">john_dev</span>
            <span class="caption-text">${caption}</span>
        </div>
        <div class="post-comments">
            <span class="view-comments">Be the first to comment</span>
        </div>
        <div class="post-time">Just now</div>
    `;
    return post;
}

// Search functionality
document.getElementById('searchInput').addEventListener('input', function(e) {
    const searchTerm = e.target.value.toLowerCase();
    if (searchTerm.length > 0) {
        // Simulate search results
        console.log(`Searching for: ${searchTerm}`);
    }
});

// Show notification
function showNotification(message) {
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 70px;
        right: 20px;
        background: #262626;
        color: white;
        padding: 12px 16px;
        border-radius: 8px;
        z-index: 1001;
        font-size: 14px;
    `;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.remove();
    }, 3000);
}

// Close modal when clicking outside
window.addEventListener('click', function(event) {
    const modal = document.getElementById('createModal');
    if (event.target === modal) {
        closeModal();
    }
});

// Simulate real-time updates
setInterval(() => {
    const posts = document.querySelectorAll('.post-time');
    posts.forEach(timeElement => {
        if (timeElement.textContent === 'Just now') {
            timeElement.textContent = '1 minute ago';
        }
    });
}, 60000);