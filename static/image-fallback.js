// Image Fallback Handler - Fixes broken profile images
document.addEventListener('DOMContentLoaded', function() {
    handleImageErrors();
});

function handleImageErrors() {
    const images = document.querySelectorAll('img');
    
    images.forEach(img => {
        // Add error handler
        img.addEventListener('error', function() {
            if (!this.dataset.fallbackAttempted) {
                this.dataset.fallbackAttempted = 'true';
                
                // Extract username from alt attribute or generate random
                const username = this.alt || 'User';
                const cleanUsername = username.replace(/[^a-zA-Z0-9]/g, '');
                
                // Set fallback avatar
                this.src = `https://ui-avatars.com/api/?name=${encodeURIComponent(cleanUsername)}&background=random&size=150&bold=true`;
            }
        });
        
        // Check if image src is empty or invalid
        if (!img.src || img.src === window.location.href || img.src.includes('null') || img.src.includes('undefined')) {
            const username = img.alt || 'User';
            const cleanUsername = username.replace(/[^a-zA-Z0-9]/g, '');
            img.src = `https://ui-avatars.com/api/?name=${encodeURIComponent(cleanUsername)}&background=random&size=150&bold=true`;
        }
    });
}

// Re-check images after dynamic content loads
const observer = new MutationObserver(function(mutations) {
    mutations.forEach(function(mutation) {
        if (mutation.addedNodes.length) {
            handleImageErrors();
        }
    });
});

observer.observe(document.body, {
    childList: true,
    subtree: true
});
