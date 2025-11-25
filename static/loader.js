// LinkedIn-style Page Loader
window.addEventListener('load', function() {
    const loader = document.getElementById('page-loader');
    if (loader) {
        loader.classList.add('loader-fade-out');
        setTimeout(() => loader.remove(), 500);
    }
});
