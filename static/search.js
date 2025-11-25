// Global Search Functionality
document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('searchInput');
    const searchResults = document.getElementById('searchResults');
    let searchTimeout;

    if (searchInput && searchResults) {
        searchInput.addEventListener('input', function(e) {
            const query = e.target.value.trim();
            
            clearTimeout(searchTimeout);
            
            if (query.length < 2) {
                searchResults.style.display = 'none';
                return;
            }
            
            searchTimeout = setTimeout(() => {
                performSearch(query);
            }, 300);
        });

        // Close search results when clicking outside
        document.addEventListener('click', function(e) {
            if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
                searchResults.style.display = 'none';
            }
        });
    }

    async function performSearch(query) {
        try {
            const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
            const data = await response.json();
            
            if (data.success) {
                displaySearchResults(data);
            } else {
                searchResults.innerHTML = '<div class="search-empty">No results found</div>';
                searchResults.style.display = 'block';
            }
        } catch (error) {
            console.error('Search error:', error);
            searchResults.innerHTML = '<div class="search-empty">Error searching</div>';
            searchResults.style.display = 'block';
        }
    }

    function displaySearchResults(data) {
        let html = '';
        
        // Display users
        if (data.users && data.users.length > 0) {
            html += '<div class="search-section"><div class="search-section-title">People</div>';
            data.users.forEach(user => {
                const profileImage = user.profile_image || `https://ui-avatars.com/api/?name=${user.username}&background=random&size=40`;
                html += `
                    <a href="/profile/${user.username}" class="search-result-item">
                        <img src="${profileImage}" alt="${user.username}">
                        <div class="search-result-info">
                            <div class="search-result-name">${user.username}</div>
                            <div class="search-result-meta">${user.connections_count} connections</div>
                        </div>
                    </a>
                `;
            });
            html += '</div>';
        }
        
        // Display posts
        if (data.posts && data.posts.length > 0) {
            html += '<div class="search-section"><div class="search-section-title">Posts</div>';
            data.posts.forEach(post => {
                const profileImage = post.profile_image || `https://ui-avatars.com/api/?name=${post.username}&background=random&size=40`;
                const content = post.content.length > 60 ? post.content.substring(0, 60) + '...' : post.content;
                const tags = post.tags ? post.tags : '';
                const displayText = tags ? `${content} ${tags}` : content;
                html += `
                    <a href="/" class="search-result-item" onclick="event.preventDefault(); navigateToPost(${post.id});">
                        <img src="${profileImage}" alt="${post.username}">
                        <div class="search-result-info">
                            <div class="search-result-name">@${post.username}</div>
                            <div class="search-result-meta">${displayText}</div>
                        </div>
                    </a>
                `;
            });
            html += '</div>';
        }
        
        // Display code snippets
        if (data.snippets && data.snippets.length > 0) {
            html += '<div class="search-section"><div class="search-section-title">Code Snippets</div>';
            data.snippets.forEach(snippet => {
                const profileImage = snippet.profile_image || `https://ui-avatars.com/api/?name=${snippet.username}&background=random&size=40`;
                const description = snippet.description ? (snippet.description.length > 50 ? snippet.description.substring(0, 50) + '...' : snippet.description) : '';
                html += `
                    <a href="/snippets#snippet-${snippet.id}" class="search-result-item">
                        <img src="${profileImage}" alt="${snippet.username}">
                        <div class="search-result-info">
                            <div class="search-result-name">${snippet.title}</div>
                            <div class="search-result-meta">${snippet.language} • ${description}</div>
                        </div>
                    </a>
                `;
            });
            html += '</div>';
        }
        
        if (!html) {
            html = '<div class="search-empty">No results found</div>';
        }
        
        searchResults.innerHTML = html;
        searchResults.style.display = 'block';
    }

    // Navigate to post - go to home page or scroll to post
    window.navigateToPost = function(postId) {
        if (searchResults) searchResults.style.display = 'none';
        if (searchInput) searchInput.value = '';
        
        // Check if we're already on home page
        if (window.location.pathname === '/') {
            // Already on home page, just scroll to post
            scrollToPostById(postId);
        } else {
            // Store the post ID to highlight after navigation
            sessionStorage.setItem('highlightPostId', postId);
            
            // Navigate to home page
            window.location.href = '/';
        }
    };

    // Function to scroll to a post by ID
    function scrollToPostById(postId) {
        // Find the post element on the page
        const posts = document.querySelectorAll('.post-card');
        let foundPost = null;
        
        posts.forEach(post => {
            const postElement = post;
            // Check if this post contains the post ID
            const likeBtn = postElement.querySelector('[onclick*="' + postId + '"]');
            if (likeBtn) {
                foundPost = postElement;
            }
        });
        
        if (foundPost) {
            // Scroll to the post
            foundPost.scrollIntoView({ behavior: 'smooth', block: 'center' });
            
            // Highlight the post temporarily
            foundPost.style.border = '2px solid #0095f6';
            foundPost.style.boxShadow = '0 0 20px rgba(0, 149, 246, 0.3)';
            foundPost.style.transition = 'all 0.3s ease';
            
            setTimeout(() => {
                foundPost.style.border = '';
                foundPost.style.boxShadow = '';
            }, 2000);
        }
    }

    // Check if there's a post to highlight on page load
    const highlightPostId = sessionStorage.getItem('highlightPostId');
    if (highlightPostId && window.location.pathname === '/') {
        sessionStorage.removeItem('highlightPostId');
        
        // Wait for page to fully load
        setTimeout(() => {
            scrollToPostById(highlightPostId);
        }, 500);
    }
});
