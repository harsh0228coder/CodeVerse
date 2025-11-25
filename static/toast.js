// Toast Notification System
function showToast(message, type = 'success', title = '') {
    const container = document.getElementById('toast-container') || createToastContainer();
    
    const icons = {
        success: '✓',
        error: '✕',
        info: 'ℹ'
    };
    
    const titles = {
        success: title || 'Success!',
        error: title || 'Error!',
        info: title || 'Info'
    };
    
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <div class="toast-icon">${icons[type]}</div>
        <div class="toast-content">
            <div class="toast-title">${titles[type]}</div>
            <div class="toast-message">${message}</div>
        </div>
    `;
    
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function createToastContainer() {
    const container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    document.body.appendChild(container);
    return container;
}

// Auto-show toast from flash messages
document.addEventListener('DOMContentLoaded', function() {
    const flashMessages = document.querySelectorAll('.flash-message');
    flashMessages.forEach(msg => {
        const type = msg.classList.contains('success') ? 'success' : 
                     msg.classList.contains('error') ? 'error' : 'info';
        showToast(msg.textContent.trim(), type);
        msg.style.display = 'none';
    });
});
