// Notification System - Global for all pages

// Format date time for notifications
function formatDateTime(timestamp) {
    const date = new Date(timestamp.replace(' ', 'T') + 'Z');
    const now = new Date();
    
    if (isNaN(date.getTime())) return timestamp;
    
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    
    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m`;
    if (diffHours < 24) return `${diffHours}h`;
    if (diffDays < 7) return `${diffDays}d`;
    
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function updateNotificationCount() {
    const badge = document.getElementById('notificationBadge');
    if (!badge) return;
    
    fetch('/api/notifications/unread-count')
        .then(response => response.json())
        .then(data => {
            if (data.success && data.unread_count > 0) {
                badge.textContent = data.unread_count;
                badge.style.display = 'block';
            } else {
                badge.style.display = 'none';
            }
        })
        .catch(error => console.error('Error fetching notification count:', error));
}

function updateMessagesBadge() {
    const badge = document.getElementById('messagesBadge');
    if (!badge) return;
    
    fetch('/api/messages/unread-count')
        .then(response => response.json())
        .then(data => {
            if (data.success && data.unread_count > 0) {
                badge.textContent = data.unread_count;
                badge.style.display = 'block';
            } else {
                badge.style.display = 'none';
            }
        })
        .catch(error => console.error('Error fetching messages count:', error));
}

function toggleNotifications() {
    const dropdown = document.getElementById('notificationDropdown');
    if (!dropdown) return;
    
    const isVisible = dropdown.style.display === 'block';
    
    if (isVisible) {
        dropdown.style.display = 'none';
    } else {
        dropdown.style.display = 'block';
        loadNotifications();
    }
}

function loadNotifications() {
    const listElement = document.getElementById('notificationList');
    if (!listElement) return;
    
    listElement.innerHTML = '<div class="notification-loading">Loading...</div>';

    fetch('/api/notifications')
        .then(response => {
            if (!response.ok) throw new Error('Network response was not ok');
            return response.json();
        })
        .then(data => {
            if (data.success && data.notifications) {
                displayNotifications(data.notifications);
            } else {
                listElement.innerHTML = '<div class="notification-empty">No notifications</div>';
            }
        })
        .catch(error => {
            console.error('Error loading notifications:', error);
            listElement.innerHTML = '<div class="notification-empty">Failed to load notifications</div>';
        });
}

function displayNotifications(notifications) {
    const listElement = document.getElementById('notificationList');
    if (!listElement) return;
    
    if (notifications.length === 0) {
        listElement.innerHTML = '<div class="notification-empty">No notifications yet</div>';
        return;
    }

    let html = '';
    notifications.forEach(notif => {
        const unreadClass = notif.is_read ? '' : 'unread';
        const profileImg = notif.actor.profile_image || `https://ui-avatars.com/api/?name=${encodeURIComponent(notif.actor.username)}&background=random&size=40`;
        const actorName = escapeHtml(notif.actor.full_name || notif.actor.username);
        const formattedTime = formatDateTime(notif.created_at);
        
        let message = '';
        let clickAction = `window.location.href='/profile/${encodeURIComponent(notif.actor.username)}'`;
        
        if (notif.type === 'connect') {
            message = `<strong>${actorName}</strong> connected with you`;
        } else if (notif.type === 'like') {
            message = `<strong>${actorName}</strong> liked your post`;
            clickAction = notif.post_id ? `window.location.href='/post/${notif.post_id}'` : `window.location.href='/'`;
        } else if (notif.type === 'snippet_like') {
            message = `<strong>${actorName}</strong> liked your code snippet`;
            clickAction = notif.post_id ? `window.location.href='/snippets#snippet-${notif.post_id}'` : `window.location.href='/snippets'`;
        } else if (notif.type === 'comment') {
            message = `<strong>${actorName}</strong> commented on your post`;
            clickAction = notif.post_id ? `window.location.href='/post/${notif.post_id}'` : `window.location.href='/'`;
        } else if (notif.type === 'profile_view') {
            message = `<strong>${actorName}</strong> viewed your profile`;
        }

        html += `
            <div class="notification-item ${unreadClass}" data-notification-id="${notif.id}">
                <div class="notification-main" onclick="${clickAction}">
                    <img src="${profileImg}" alt="${escapeHtml(notif.actor.username)}" onerror="this.src='https://ui-avatars.com/api/?name=User&background=random&size=40'">
                    <div class="notification-content">
                        <div>${message}</div>
                        <p>${formattedTime}</p>
                    </div>
                </div>
                <button class="delete-notification-btn" onclick="event.stopPropagation(); deleteNotification(${notif.id})" title="Delete">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `;
    });

    listElement.innerHTML = html;
}

function markAllAsRead() {
    fetch('/api/notifications/mark-read', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            document.querySelectorAll('.notification-item').forEach(item => {
                item.classList.remove('unread');
            });
            const badge = document.getElementById('notificationBadge');
            if (badge) badge.style.display = 'none';
        }
    })
    .catch(error => console.error('Error marking notifications as read:', error));
}

function deleteNotification(notificationId) {
    fetch(`/api/notifications/${notificationId}/delete`, {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            const notifElement = document.querySelector(`[data-notification-id="${notificationId}"]`);
            if (notifElement) {
                notifElement.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
                notifElement.style.opacity = '0';
                notifElement.style.transform = 'translateX(100%)';
                setTimeout(() => {
                    notifElement.remove();
                    const listElement = document.getElementById('notificationList');
                    if (listElement && !listElement.querySelector('.notification-item')) {
                        listElement.innerHTML = '<div class="notification-empty">No notifications yet</div>';
                    }
                }, 300);
            }
            updateNotificationCount();
        }
    })
    .catch(error => console.error('Error deleting notification:', error));
}

function clearAllNotifications() {
    if (!confirm('Are you sure you want to delete all notifications?')) {
        return;
    }

    fetch('/api/notifications/delete-all', {
        method: 'POST'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            const listElement = document.getElementById('notificationList');
            if (listElement) {
                listElement.innerHTML = '<div class="notification-empty">No notifications yet</div>';
            }
            const badge = document.getElementById('notificationBadge');
            if (badge) badge.style.display = 'none';
        }
    })
    .catch(error => console.error('Error clearing notifications:', error));
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    // Load notification count and messages badge
    updateNotificationCount();
    updateMessagesBadge();
    
    // Check for new notifications and messages every 30 seconds
    setInterval(() => {
        updateNotificationCount();
        updateMessagesBadge();
    }, 30000);
    
    // Close notification dropdown when clicking outside
    document.addEventListener('click', function(event) {
        const dropdown = document.getElementById('notificationDropdown');
        const notificationBtn = document.getElementById('notificationBtn');
        
        if (dropdown && dropdown.style.display === 'block') {
            if (!dropdown.contains(event.target) && !notificationBtn.contains(event.target)) {
                dropdown.style.display = 'none';
            }
        }
    });
});
