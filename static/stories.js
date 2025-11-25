// Stories functionality
let currentStoryIndex = 0;
let currentUserStories = [];
let allUserStories = [];
let storyTimer = null;
let storyDuration = 5000; // 5 seconds per story

// Load stories on page load
document.addEventListener('DOMContentLoaded', () => {
    loadStories();
    setupCreateStoryModal();
});

// Load all stories
async function loadStories() {
    try {
        const response = await fetch('/api/stories');
        const data = await response.json();
        
        if (data.success) {
            allUserStories = data.stories;
            renderStories(data.stories);
        }
    } catch (error) {
        console.error('Error loading stories:', error);
    }
}

// Render story circles
function renderStories(stories) {
    const container = document.getElementById('storiesContainer');
    if (!container) return;
    
    container.innerHTML = '';
    
    // Check if user has their own story
    const ownStory = stories.find(story => story.is_own);
    const userAvatar = document.querySelector('.composer-avatar')?.src || document.querySelector('.user-profile img')?.src || 'https://ui-avatars.com/api/?name=You&background=0095f6&color=fff&size=70';
    
    // Create story circle - shows user's story if exists, otherwise create button
    const createBtn = document.createElement('div');
    createBtn.className = 'story-circle';
    createBtn.style.cursor = 'pointer';
    
    if (ownStory) {
        // User has a story - show it with preview
        const openViewer = () => openStoryViewer(ownStory.user_id);
        createBtn.addEventListener('click', openViewer);
        createBtn.addEventListener('touchstart', openViewer);
        const viewedClass = ownStory.all_viewed ? 'viewed' : '';
        createBtn.innerHTML = `
            <div class="story-avatar own has-story ${viewedClass}">
                <img src="${ownStory.latest_media}" alt="Your Story">
                <div class="add-story-btn" id="addStoryBtn">+</div>
            </div>
            <div class="story-username">Your Story</div>
        `;
        const addBtn = createBtn.querySelector('#addStoryBtn');
        addBtn.addEventListener('click', (e) => { e.stopPropagation(); openCreateStoryModal(); });
        addBtn.addEventListener('touchstart', (e) => { e.stopPropagation(); openCreateStoryModal(); });
    } else {
        // No story - show create button
        const openModal = () => openCreateStoryModal();
        createBtn.addEventListener('click', openModal);
        createBtn.addEventListener('touchstart', openModal);
        createBtn.innerHTML = `
            <div class="story-avatar own">
                <img src="${userAvatar}" alt="Create Story">
                <div class="add-story-btn">+</div>
            </div>
            <div class="story-username">Create Story</div>
        `;
    }
    container.appendChild(createBtn);
    
    // Show message if no other stories
    const otherStories = stories.filter(story => !story.is_own);
    if (otherStories.length === 0) {
        const message = document.createElement('div');
        message.style.cssText = 'color: #8e8e8e; flex: 1; padding: 20px; display: flex; align-items: center; justify-content: center;';
        message.textContent = 'No stories from connections yet';
        container.appendChild(message);
        return;
    }
    
    // Render other users' stories
    otherStories.forEach(story => {
        const storyCircle = document.createElement('div');
        storyCircle.className = 'story-circle';
        const openViewer = () => openStoryViewer(story.user_id);
        storyCircle.addEventListener('click', openViewer);
        storyCircle.addEventListener('touchstart', openViewer);
        
        const avatarClass = story.all_viewed ? 'viewed' : 'unviewed';
        
        storyCircle.innerHTML = `
            <div class="story-avatar ${avatarClass}">
                <img src="${story.profile_image}" alt="${story.username}">
            </div>
            <div class="story-username">${story.username}</div>
        `;
        
        container.appendChild(storyCircle);
    });
}

// Open story viewer
async function openStoryViewer(userId) {
    try {
        const response = await fetch(`/api/stories/user/${userId}`);
        const data = await response.json();
        
        if (data.success) {
            currentUserStories = data.data.stories;
            currentStoryIndex = 0;
            window.currentStoryUserId = data.data.user.id;
            
            const viewer = document.getElementById('storyViewer');
            viewer.classList.add('active');
            document.body.style.overflow = 'hidden';
            
            showStory(0, data.data.user);
        }
    } catch (error) {
        console.error('Error loading user stories:', error);
    }
}

// Show specific story
function showStory(index, user) {
    if (index < 0 || index >= currentUserStories.length) {
        closeStoryViewer();
        return;
    }
    
    currentStoryIndex = index;
    const story = currentUserStories[index];
    
    // Update progress bars
    const progressContainer = document.getElementById('storyProgress');
    progressContainer.innerHTML = '';
    
    currentUserStories.forEach((_, i) => {
        const bar = document.createElement('div');
        bar.className = 'progress-bar';
        bar.innerHTML = '<div class="progress-fill"></div>';
        progressContainer.appendChild(bar);
    });
    
    // Update user info
    document.getElementById('storyUserAvatar').src = user.profile_image;
    document.getElementById('storyUsername').textContent = user.username;
    document.getElementById('storyTime').textContent = formatStoryTime(story.created_at);
    
    // Update media
    const mediaContainer = document.getElementById('storyMedia');
    if (story.media_type === 'text') {
        mediaContainer.innerHTML = `<div class="text-story-container"><p class="text-story-content">${story.caption || ''}</p></div>`;
    } else if (story.media_type === 'video') {
        mediaContainer.innerHTML = `<video src="${story.media_url}" autoplay muted></video>`;
    } else {
        mediaContainer.innerHTML = `<img src="${story.media_url}" alt="Story">`;
    }
    
    // Update caption (only for media stories)
    const captionEl = document.getElementById('storyCaption');
    if (story.media_type !== 'text' && story.caption) {
        captionEl.textContent = story.caption;
        captionEl.style.display = 'block';
    } else {
        captionEl.style.display = 'none';
    }
    
    // Mark as viewed
    fetch(`/api/stories/${story.id}/view`, { method: 'POST' }).then(() => {
        // Reload stories to update border color
        if (window.currentStoryUserId === parseInt(document.body.dataset.userId || '0')) {
            setTimeout(() => loadStories(), 100);
        }
    });
    
    // Show/hide story actions based on ownership
    const actionsContainer = document.getElementById('storyActions');
    if (actionsContainer && window.currentStoryUserId) {
        const currentUserId = parseInt(document.body.dataset.userId || '0');
        actionsContainer.style.display = window.currentStoryUserId === currentUserId ? 'flex' : 'none';
    }
    
    // Start progress animation
    startStoryProgress(index);
    
    // Show/hide navigation buttons
    document.querySelector('.story-nav.prev').style.display = index > 0 ? 'block' : 'none';
    document.querySelector('.story-nav.next').style.display = index < currentUserStories.length - 1 ? 'block' : 'none';
}

// Start story progress animation
function startStoryProgress(index) {
    clearTimeout(storyTimer);
    
    const progressBars = document.querySelectorAll('.progress-bar');
    
    // Fill previous bars
    progressBars.forEach((bar, i) => {
        const fill = bar.querySelector('.progress-fill');
        if (i < index) {
            fill.style.width = '100%';
        } else if (i === index) {
            fill.style.width = '0%';
            setTimeout(() => {
                fill.style.transition = `width ${storyDuration}ms linear`;
                fill.style.width = '100%';
            }, 50);
        } else {
            fill.style.width = '0%';
        }
    });
    
    // Auto advance to next story
    storyTimer = setTimeout(() => {
        nextStory();
    }, storyDuration);
}

// Navigate stories
function prevStory() {
    if (currentStoryIndex > 0) {
        const user = {
            profile_image: document.getElementById('storyUserAvatar').src,
            username: document.getElementById('storyUsername').textContent
        };
        showStory(currentStoryIndex - 1, user);
    }
}

function nextStory() {
    if (currentStoryIndex < currentUserStories.length - 1) {
        const user = {
            profile_image: document.getElementById('storyUserAvatar').src,
            username: document.getElementById('storyUsername').textContent
        };
        showStory(currentStoryIndex + 1, user);
    } else {
        // Move to next user's stories
        const currentUserId = allUserStories.findIndex(s => 
            s.username === document.getElementById('storyUsername').textContent
        );
        
        if (currentUserId >= 0 && currentUserId < allUserStories.length - 1) {
            openStoryViewer(allUserStories[currentUserId + 1].user_id);
        } else {
            closeStoryViewer();
        }
    }
}

// Close story viewer
function closeStoryViewer() {
    clearTimeout(storyTimer);
    document.getElementById('storyViewer').classList.remove('active');
    document.body.style.overflow = '';
    loadStories(); // Reload to update viewed status
}

// Format story time
function formatStoryTime(timestamp) {
    const now = new Date();
    const time = new Date(timestamp);
    const diff = Math.floor((now - time) / 1000);
    
    if (diff < 60) return 'Just now';
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
}

// Create story modal
function setupCreateStoryModal() {
    const modal = document.getElementById('createStoryModal');
    const uploadArea = document.getElementById('storyUploadArea');
    const fileInput = document.getElementById('storyFileInput');
    const preview = document.getElementById('storyPreview');
    const captionInput = document.getElementById('storyCaptionInput');
    const postBtn = document.getElementById('postStoryBtn');
    
    if (!modal) return;
    
    uploadArea.onclick = () => fileInput.click();
    
    fileInput.onchange = (e) => {
        const file = e.target.files[0];
        if (file) {
            uploadArea.querySelector('p').textContent = file.name;
        }
    };
    
    // Enable post button when caption has text
    captionInput.oninput = () => {
        postBtn.disabled = !captionInput.value.trim() && !fileInput.files[0];
    };
    
    postBtn.onclick = () => createStory(fileInput.files[0], captionInput.value);
}

function openCreateStoryModal() {
    document.getElementById('createStoryModal').classList.add('active');
    document.body.style.overflow = 'hidden';
}

function closeCreateStoryModal() {
    const modal = document.getElementById('createStoryModal');
    modal.classList.remove('active');
    document.body.style.overflow = '';
    
    // Reset form
    document.getElementById('storyFileInput').value = '';
    document.getElementById('storyUploadArea').querySelector('p').textContent = 'Click to upload media';
    document.getElementById('storyCaptionInput').value = '';
    document.getElementById('postStoryBtn').disabled = true;
}

// Create story
async function createStory(file, caption) {
    const trimmedCaption = caption.trim();
    if (!file && !trimmedCaption) return;
    
    const postBtn = document.getElementById('postStoryBtn');
    postBtn.disabled = true;
    postBtn.textContent = 'Posting...';
    
    try {
        if (file) {
            // Story with media
            const reader = new FileReader();
            reader.onload = async (e) => {
                const mediaUrl = e.target.result;
                const mediaType = file.type.startsWith('video') ? 'video' : 'image';
                
                const response = await fetch('/api/stories/create', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ media_url: mediaUrl, media_type: mediaType, caption: trimmedCaption })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    closeCreateStoryModal();
                    loadStories();
                    showToast('Story posted successfully!', 'success');
                } else {
                    showToast(data.message || 'Failed to post story', 'error');
                }
                
                postBtn.disabled = false;
                postBtn.textContent = 'Post Story';
            };
            reader.readAsDataURL(file);
        } else {
            // Text-only story
            const response = await fetch('/api/stories/create', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ media_url: 'text', media_type: 'text', caption: trimmedCaption })
            });
            
            const data = await response.json();
            
            if (data.success) {
                closeCreateStoryModal();
                loadStories();
                showToast('Story posted successfully!', 'success');
            } else {
                showToast(data.message || 'Failed to post story', 'error');
            }
            
            postBtn.disabled = false;
            postBtn.textContent = 'Post Story';
        }
    } catch (error) {
        console.error('Error creating story:', error);
        showToast('Failed to post story', 'error');
        postBtn.disabled = false;
        postBtn.textContent = 'Post Story';
    }
}

// Show story viewers
async function showStoryViewers() {
    const story = currentUserStories[currentStoryIndex];
    
    try {
        const response = await fetch(`/api/stories/${story.id}/viewers`);
        const data = await response.json();
        
        if (data.success) {
            const modal = document.getElementById('viewersModal');
            const list = document.getElementById('viewersList');
            
            list.innerHTML = '';
            
            if (data.viewers.length === 0) {
                list.innerHTML = '<p style="text-align: center; padding: 20px; color: #8e8e8e;">No views yet</p>';
            } else {
                data.viewers.forEach(viewer => {
                    const item = document.createElement('div');
                    item.className = 'viewer-item';
                    item.innerHTML = `
                        <img src="${viewer.profile_image}" alt="${viewer.username}">
                        <div class="viewer-info">
                            <div class="name">${viewer.full_name || viewer.username}</div>
                            <div class="time">${formatStoryTime(viewer.viewed_at)}</div>
                        </div>
                    `;
                    list.appendChild(item);
                });
            }
            
            modal.classList.add('active');
        }
    } catch (error) {
        console.error('Error loading viewers:', error);
    }
}

function closeViewersModal() {
    document.getElementById('viewersModal').classList.remove('active');
}

// Delete story
async function deleteCurrentStory() {
    if (!confirm('Delete this story?')) return;
    
    const story = currentUserStories[currentStoryIndex];
    
    try {
        const response = await fetch(`/api/stories/${story.id}/delete`, {
            method: 'DELETE'
        });
        
        const data = await response.json();
        
        if (data.success) {
            showToast('Story deleted', 'success');
            currentUserStories.splice(currentStoryIndex, 1);
            
            if (currentUserStories.length === 0) {
                closeStoryViewer();
            } else {
                if (currentStoryIndex >= currentUserStories.length) {
                    currentStoryIndex = currentUserStories.length - 1;
                }
                const user = {
                    profile_image: document.getElementById('storyUserAvatar').src,
                    username: document.getElementById('storyUsername').textContent
                };
                showStory(currentStoryIndex, user);
            }
        }
    } catch (error) {
        console.error('Error deleting story:', error);
        showToast('Failed to delete story', 'error');
    }
}

// Keyboard navigation
document.addEventListener('keydown', (e) => {
    const viewer = document.getElementById('storyViewer');
    if (!viewer || !viewer.classList.contains('active')) return;
    
    if (e.key === 'ArrowLeft') prevStory();
    if (e.key === 'ArrowRight') nextStory();
    if (e.key === 'Escape') closeStoryViewer();
});

// Toast notification helper
function showToast(message, type = 'success') {
    // Create toast container if it doesn't exist
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    
    const icons = {
        success: '✓',
        error: '✕',
        info: 'ℹ'
    };
    
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <div class="toast-icon">${icons[type] || 'ℹ'}</div>
        <div class="toast-content">
            <div class="toast-message">${message}</div>
        </div>
    `;
    
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}
