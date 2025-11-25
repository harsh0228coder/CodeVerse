// Modal System for Likes and Comments

// Show Likes Modal
async function showLikes(postId) {
    const modal = document.getElementById('likesModal');
    const modalBody = document.getElementById('likesModalBody');
    
    // Show modal with flex to center it
    modal.style.display = 'flex';
    modal.style.visibility = 'visible';
    modal.style.opacity = '1';
    modalBody.innerHTML = '<div class="modal-loading"></div>';
    
    try {
        const response = await fetch(`/api/post/${postId}/likes`);
        const data = await response.json();
        
        if (data.success && data.likes.length > 0) {
            let html = '';
            data.likes.forEach(user => {
                const profileImage = user.profile_image || `https://ui-avatars.com/api/?name=${user.username}&background=random&size=36`;
                html += `
                    <div class="list-item">
                        <img src="${profileImage}" alt="${user.username}">
                        <div class="list-item-content">
                            <a href="/profile/${user.username}" class="list-item-username">${user.username}</a>
                        </div>
                    </div>
                `;
            });
            modalBody.innerHTML = html;
        } else {
            modalBody.innerHTML = '<div class="modal-message">No likes yet.</div>';
        }
    } catch (error) {
        console.error('Error:', error);
        modalBody.innerHTML = '<div class="modal-message" style="color: #ed4956;">Failed to load likes.</div>';
    }
}

// Show Comments Modal
async function showComments(postId) {
    const modal = document.getElementById('commentsModal');
    const modalBody = document.getElementById('commentsModalBody');
    
    // Show modal
    modal.style.display = 'flex';
    modal.style.visibility = 'visible';
    modal.style.opacity = '1';
    modalBody.innerHTML = '<div class="modal-loading"></div>';
    
    try {
        const response = await fetch(`/api/post/${postId}/comments`);
        const data = await response.json();
        
        if (data.success && data.comments.length > 0) {
            let html = '';
            data.comments.forEach(comment => {
                const profileImage = comment.profile_image || `https://ui-avatars.com/api/?name=${comment.username}&background=random&size=36`;
                const timeAgo = formatTimeAgo(comment.created_at);
                html += `
                    <div class="list-item">
                        <img src="${profileImage}" alt="${comment.username}">
                        <div class="list-item-content">
                            <a href="/profile/${comment.username}" class="list-item-username">${comment.username}</a>
                            <p class="list-item-text">${escapeHtml(comment.comment_text)}</p>
                            <div class="list-item-time">${timeAgo}</div>
                        </div>
                    </div>
                `;
            });
            modalBody.innerHTML = html;
        } else {
            modalBody.innerHTML = '<div class="modal-message">No comments yet.</div>';
        }
    } catch (error) {
        console.error('Error:', error);
        modalBody.innerHTML = '<div class="modal-message" style="color: #ed4956;">Failed to load comments.</div>';
    }
}

// Close Modal
function closeModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.style.visibility = 'hidden';
        modal.style.opacity = '0';
    }
}

// Close modal when clicking outside
document.addEventListener('click', function(event) {
    if (event.target.classList.contains('modal-overlay')) {
        event.target.style.visibility = 'hidden';
        event.target.style.opacity = '0';
    }
});

// Utility: Format time ago
function formatTimeAgo(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const seconds = Math.floor((now - date) / 1000);
    
    if (seconds < 60) return 'just now';
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes}m ago`;
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    if (days < 7) return `${days}d ago`;
    const weeks = Math.floor(days / 7);
    if (weeks < 4) return `${weeks}w ago`;
    return date.toLocaleDateString();
}

// Utility: Escape HTML to prevent XSS
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Show Connections Modal
async function showConnections(userId) {
    const modal = document.getElementById('connectionsModal');
    const modalBody = document.getElementById('connectionsModalBody');
    
    // Show modal
    modal.style.display = 'flex';
    modal.style.visibility = 'visible';
    modal.style.opacity = '1';
    modalBody.innerHTML = '<div class="modal-loading"></div>';
    
    try {
        const response = await fetch(`/api/user/${userId}/connections`);
        const data = await response.json();
        
        if (data.success && data.connections.length > 0) {
            let html = '';
            data.connections.forEach(user => {
                const profileImage = user.profile_image || `https://ui-avatars.com/api/?name=${user.username}&background=random&size=36`;
                const bio = user.bio ? `<p class="list-item-text">${escapeHtml(user.bio)}</p>` : '';
                // Check if this is the current user's own profile
                const connectBtn = user.is_connected ? 
                    `<button class="instagram-btn-following" onclick="disconnectUser(${user.id}, this)">Connected</button>` :
                    `<button class="instagram-btn-follow" onclick="connectUser(${user.id}, this)">Connect</button>`;
                
                html += `
                    <div class="list-item user-list-item">
                        <a href="/profile/${user.username}" style="display: flex; align-items: center; gap: 12px; text-decoration: none; color: inherit; flex: 1;">
                            <img src="${profileImage}" alt="${user.username}">
                            <div class="list-item-content">
                                <div class="list-item-username">${user.username}</div>
                                ${bio}
                            </div>
                        </a>
                        <div class="user-list-action">${connectBtn}</div>
                    </div>
                `;
            });
            modalBody.innerHTML = html;
        } else {
            modalBody.innerHTML = '<div class="modal-message">No connections yet.</div>';
        }
    } catch (error) {
        console.error('Error:', error);
        modalBody.innerHTML = '<div class="modal-message" style="color: #ed4956;">Failed to load connections.</div>';
    }
}

// Connect/Disconnect User from Modal
async function connectUser(userId, button) {
    try {
        const response = await fetch(`/api/connect/${userId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();
        if (data.success) {
            button.className = 'instagram-btn-following';
            button.textContent = 'Connected';
            button.onclick = function() { disconnectUser(userId, this); };
        }
    } catch (error) {
        console.error('Error:', error);
    }
}

async function disconnectUser(userId, button) {
    try {
        const response = await fetch(`/api/disconnect/${userId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();
        if (data.success) {
            button.className = 'instagram-btn-follow';
            button.textContent = 'Connect';
            button.onclick = function() { connectUser(userId, this); };
        }
    } catch (error) {
        console.error('Error:', error);
    }
}

// Show Profile Views Modal
async function showProfileViews() {
    const modal = document.getElementById('profileViewsModal');
    const modalBody = document.getElementById('profileViewsModalBody');
    
    modal.style.display = 'flex';
    modal.style.visibility = 'visible';
    modal.style.opacity = '1';
    modalBody.innerHTML = '<div class="modal-loading"></div>';
    
    try {
        const response = await fetch('/api/profile-views');
        const data = await response.json();
        
        if (data.success && data.views.length > 0) {
            let html = '';
            data.views.forEach(view => {
                const profileImage = view.profile_image || `https://ui-avatars.com/api/?name=${view.username}&background=random&size=36`;
                const fullName = view.full_name || view.username;
                const timeAgo = formatTimeAgo(view.viewed_at);
                
                html += `
                    <div class="list-item user-list-item">
                        <a href="/profile/${view.username}" style="display: flex; align-items: center; gap: 12px; text-decoration: none; color: inherit; flex: 1;">
                            <img src="${profileImage}" alt="${view.username}">
                            <div class="list-item-content">
                                <div class="list-item-username">${fullName}</div>
                                <p class="list-item-text">@${view.username}</p>
                                <div class="list-item-time">${timeAgo}</div>
                            </div>
                        </a>
                    </div>
                `;
            });
            modalBody.innerHTML = html;
        } else {
            modalBody.innerHTML = '<div class="modal-message">No profile views yet.</div>';
        }
    } catch (error) {
        console.error('Error:', error);
        modalBody.innerHTML = '<div class="modal-message" style="color: #ed4956;">Failed to load profile views.</div>';
    }
}

// ESC key to close modals
document.addEventListener('keydown', function(event) {
    if (event.key === 'Escape') {
        document.querySelectorAll('.modal-overlay').forEach(modal => {
            modal.style.visibility = 'hidden';
            modal.style.opacity = '0';
        });
    }
});
