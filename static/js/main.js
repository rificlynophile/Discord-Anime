// Enhanced JavaScript for Anime Bot Dashboard

console.log('🤖 Anime Bot Dashboard loaded successfully!');

// Auto-refresh dashboard every 5 minutes
setInterval(() => {
    if (document.hidden === false) {
        updateStats();
    }
}, 300000);

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM loaded, initializing features...');
    
    // Initialize all features
    initializeSearch();
    initializeAnimations();
    initializeStats();
    initializeAnimeSearch();
    
    // Add loading states to buttons
    addLoadingStates();
    
    // Add dark mode toggle
    addDarkModeToggle();
    
    // Initialize visual effects
    createParticles();
    addImageFallbacks();
    initializeScrollEffects();
    addButtonEffects();
    
    // Initialize pagination
    setTimeout(initializePagination, 100);
    
    // Initialize service worker
    if ('serviceWorker' in navigator) {
        navigator.serviceWorker.register('/static/sw.js')
            .then(registration => console.log('SW registered'))
            .catch(error => console.log('SW registration failed'));
    }
    
    // Add real-time search functionality
    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
        let searchTimeout;
        searchInput.addEventListener('input', function(e) {
            clearTimeout(searchTimeout);
            const query = e.target.value.trim();
            
            if (query.length > 2) {
                searchTimeout = setTimeout(() => {
                    performSearch(query);
                }, 500);
            } else {
                document.getElementById('searchResults').innerHTML = '';
            }
        });
    }
    
    // Auto-discover button functionality
    const autoDiscoverBtn = document.getElementById('autoDiscoverBtn');
    if (autoDiscoverBtn) {
        autoDiscoverBtn.addEventListener('click', function() {
            performAutoDiscover();
        });
    }
}

// Perform anime search
function performSearch(query) {
    const searchBtn = document.getElementById('searchBtn');
    const resultsDiv = document.getElementById('searchResults');
    
    if (searchBtn) searchBtn.disabled = true;
    resultsDiv.innerHTML = '<div class="text-center"><div class="spinner-border text-primary"></div><p class="mt-2">Searching...</p></div>';
    
    fetch('/api/search', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ query: query })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            displaySearchResults(data.results);
        } else {
            resultsDiv.innerHTML = `<div class="alert alert-danger">Error: ${data.error}</div>`;
        }
    })
    .catch(error => {
        resultsDiv.innerHTML = `<div class="alert alert-danger">Search failed: ${error.message}</div>`;
    })
    .finally(() => {
        if (searchBtn) searchBtn.disabled = false;
    });
}

// Display search results
function displaySearchResults(results) {
    const resultsDiv = document.getElementById('searchResults');
    
    if (results.length === 0) {
        resultsDiv.innerHTML = '<div class="alert alert-info">No results found.</div>';
        return;
    }
    
    let html = '<div class="row">';
    results.forEach(anime => {
        html += `
            <div class="col-md-6 mb-3">
                <div class="card">
                    <div class="row g-0">
                        <div class="col-4">
                            ${anime.image_url ? 
                                `<img src="${anime.image_url}" class="img-fluid rounded-start h-100" style="object-fit: cover;">` :
                                '<div class="bg-light h-100 d-flex align-items-center justify-content-center"><i class="bi bi-image text-muted"></i></div>'
                            }
                        </div>
                        <div class="col-8">
                            <div class="card-body p-3">
                                <h6 class="card-title">${anime.title}</h6>
                                ${anime.title_english ? `<small class="text-muted">${anime.title_english}</small><br>` : ''}
                                <small class="text-muted">Score: ${anime.score || 'N/A'} | Episodes: ${anime.episodes || '?'}</small><br>
                                <small class="text-muted">Status: ${anime.status || 'Unknown'}</small>
                                <div class="mt-2">
                                    <button class="btn btn-primary btn-sm" onclick="trackAnime(${anime.mal_id}, this)" data-anime-title="${anime.title || 'Unknown'}">
                                        <i class="bi bi-plus"></i> Track
                                    </button>
                                    <a href="${anime.url}" target="_blank" class="btn btn-outline-secondary btn-sm">
                                        <i class="bi bi-box-arrow-up-right"></i> MAL
                                    </a>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });
    html += '</div>';
    
    resultsDiv.innerHTML = html;
}

// Track anime function
function trackAnime(animeId, button) {
    const btn = button;
    const title = btn.getAttribute('data-anime-title') || btn.getAttribute('data-title') || 'Unknown';
    const originalText = btn.innerHTML;
    
    btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
    btn.disabled = true;
    
    fetch('/api/track', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ anime_id: animeId })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast(`Successfully tracked "${title}"!`, 'success');
            btn.innerHTML = '<i class="bi bi-check"></i> Tracked';
            btn.classList.remove('btn-primary');
            btn.classList.add('btn-success');
        } else {
            showToast(`Failed to track "${title}": ${data.message}`, 'error');
            btn.innerHTML = originalText;
            btn.disabled = false;
        }
    })
    .catch(error => {
        showToast(`Error tracking anime: ${error.message}`, 'error');
        btn.innerHTML = originalText;
        btn.disabled = false;
    });
}

// Untrack anime function with safer parameter handling
function untrackAnimeById(button) {
    const animeId = button.getAttribute('data-anime-id');
    const title = button.getAttribute('data-anime-title') || 'Unknown';
    untrackAnime(animeId, title);
}

// Untrack anime function  
function untrackAnime(animeId, title) {
    if (!confirm(`Yakin ingin berhenti tracking "${title}"?`)) {
        return;
    }
    
    fetch('/api/untrack', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ anime_id: animeId })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast(`Successfully untracked "${title}"!`, 'success');
            // Remove the anime card from display
            const animeCard = document.querySelector(`[data-anime-id="${animeId}"]`);
            if (animeCard) {
                animeCard.style.transition = 'all 0.3s ease';
                animeCard.style.transform = 'scale(0)';
                animeCard.style.opacity = '0';
                setTimeout(() => animeCard.remove(), 300);
            }
        } else {
            showToast(`Failed to untrack "${title}": ${data.message}`, 'error');
        }
    })
    .catch(error => {
        showToast(`Error untracking anime: ${error.message}`, 'error');
    });
}

// Auto-discover function
function performAutoDiscover() {
    const btn = document.getElementById('autoDiscoverBtn');
    const originalText = btn.innerHTML;
    
    btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Discovering...';
    btn.disabled = true;
    
    fetch('/api/autodiscover', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast(data.message, 'success');
            // Refresh the page to show new anime
            setTimeout(() => location.reload(), 2000);
        } else {
            showToast(`Auto-discovery failed: ${data.error}`, 'error');
        }
    })
    .catch(error => {
        showToast(`Auto-discovery error: ${error.message}`, 'error');
    })
    .finally(() => {
        btn.innerHTML = originalText;
        btn.disabled = false;
    });
}

// Add local anime search functionality  
function initializeAnimeSearch() {
    const searchInput = document.getElementById('animeSearch');
    if (searchInput) {
        searchInput.addEventListener('input', function(e) {
            const query = e.target.value.toLowerCase();
            const animeCards = document.querySelectorAll('.anime-card');
            
            animeCards.forEach(card => {
                const title = card.getAttribute('data-title') || '';
                const englishTitle = card.querySelector('.card-text')?.textContent?.toLowerCase() || '';
                
                if (title.includes(query) || englishTitle.includes(query)) {
                    card.style.display = 'block';
                    card.style.animation = 'fadeIn 0.3s ease';
                } else {
                    card.style.display = 'none';
                }
            });
        });
    }
}

// Sort anime function
function sortAnime(criteria) {
    const container = document.getElementById('animeGrid');
    const cards = Array.from(container.children);
    
    cards.sort((a, b) => {
        let aValue, bValue;
        
        switch(criteria) {
            case 'title':
                aValue = a.getAttribute('data-title') || '';
                bValue = b.getAttribute('data-title') || '';
                return aValue.localeCompare(bValue);
            case 'progress':
                aValue = parseInt(a.getAttribute('data-progress')) || 0;
                bValue = parseInt(b.getAttribute('data-progress')) || 0;
                return bValue - aValue;
            case 'status':
                aValue = a.getAttribute('data-status') || '';
                bValue = b.getAttribute('data-status') || '';
                return aValue.localeCompare(bValue);
            default:
                return 0;
        }
    });
    
    // Add animation to sorting
    container.style.opacity = '0.7';
    
    setTimeout(() => {
        cards.forEach(card => container.appendChild(card));
        container.style.opacity = '1';
        
        // Add stagger animation
        cards.forEach((card, index) => {
            card.style.animationDelay = `${index * 0.1}s`;
            card.classList.add('animate__animated', 'animate__fadeInUp');
        });
    }, 200);
}

// Add dark mode toggle
function addDarkModeToggle() {
    const toggleButton = document.createElement('button');
    toggleButton.className = 'btn btn-outline-light btn-sm position-fixed';
    toggleButton.style.cssText = 'top: 20px; right: 20px; z-index: 1000; border-radius: 50px;';
    toggleButton.innerHTML = '<i class="bi bi-moon"></i>';
    
    toggleButton.addEventListener('click', function() {
        document.body.classList.toggle('dark-mode');
        const isDark = document.body.classList.contains('dark-mode');
        
        this.innerHTML = isDark ? '<i class="bi bi-sun"></i>' : '<i class="bi bi-moon"></i>';
        localStorage.setItem('darkMode', isDark);
    });
    
    document.body.appendChild(toggleButton);
    
    // Load saved dark mode preference
    if (localStorage.getItem('darkMode') === 'true') {
        document.body.classList.add('dark-mode');
        toggleButton.innerHTML = '<i class="bi bi-sun"></i>';
    }
}

// Create subtle floating particles (reduced for performance)
function createParticles() {
    // Only create particles on desktop
    if (window.innerWidth < 768) return;
    
    const particleCount = 5; // Reduced count
    
    for (let i = 0; i < particleCount; i++) {
        setTimeout(() => {
            const particle = document.createElement('div');
            particle.className = 'particle';
            particle.style.cssText = `
                width: ${Math.random() * 6 + 3}px;
                height: ${Math.random() * 6 + 3}px;
                left: ${Math.random() * 100}%;
                top: ${Math.random() * 100}%;
                animation-duration: ${Math.random() * 4 + 6}s;
                animation-delay: ${Math.random() * 3}s;
            `;
            document.body.appendChild(particle);
            
            // Remove particle after animation
            setTimeout(() => {
                if (particle.parentNode) {
                    particle.parentNode.removeChild(particle);
                }
            }, 10000);
        }, i * 200);
    }
    
    // Recreate particles less frequently
    setTimeout(createParticles, 15000);
}

// Add image fallbacks for better UX
function addImageFallbacks() {
    const images = document.querySelectorAll('img');
    images.forEach(img => {
        img.addEventListener('error', function() {
            if (this.src !== '/static/images/placeholder.svg') {
                this.src = '/static/images/placeholder.svg';
                this.style.opacity = '0.7';
            }
        });
        
        img.addEventListener('load', function() {
            this.style.opacity = '1';
            this.classList.add('success-animation');
        });
    });
}

// Initialize scroll effects
function initializeScrollEffects() {
    const cards = document.querySelectorAll('.card, .stats-card');
    
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    }, { threshold: 0.1 });
    
    cards.forEach(card => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(30px)';
        card.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
        observer.observe(card);
    });
}

// Enhanced button interactions
function addButtonEffects() {
    const buttons = document.querySelectorAll('.btn');
    buttons.forEach(button => {
        button.addEventListener('click', function(e) {
            const ripple = document.createElement('span');
            const rect = this.getBoundingClientRect();
            const size = Math.max(rect.width, rect.height);
            const x = e.clientX - rect.left - size / 2;
            const y = e.clientY - rect.top - size / 2;
            
            ripple.style.cssText = `
                position: absolute;
                width: ${size}px;
                height: ${size}px;
                left: ${x}px;
                top: ${y}px;
                background: rgba(255, 255, 255, 0.5);
                border-radius: 50%;
                pointer-events: none;
                transform: scale(0);
                animation: ripple-animation 0.6s ease-out;
            `;
            
            this.style.position = 'relative';
            this.style.overflow = 'hidden';
            this.appendChild(ripple);
            
            setTimeout(() => {
                if (ripple.parentNode) {
                    ripple.parentNode.removeChild(ripple);
                }
            }, 600);
        });
    });
}

// Toast notification system
function showToast(message, type = 'success') {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) return;
    
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `
        <div>${message}</div>
        <button onclick="this.parentElement.remove()" style="background:none;border:none;float:right;cursor:pointer;">&times;</button>
    `;
    
    toastContainer.appendChild(toast);
    
    // Show toast
    setTimeout(() => toast.classList.add('show'), 100);
    
    // Auto-hide after 5 seconds
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, 5000);
}

// Search functionality for tracking page
function initializeSearch() {
    const searchInput = document.getElementById('search-input');
    if (searchInput) {
        searchInput.addEventListener('input', function(e) {
            const searchTerm = e.target.value.toLowerCase();
            const animeItems = document.querySelectorAll('.anime-item');
            
            animeItems.forEach(item => {
                const title = item.getAttribute('data-title') || 
                             item.querySelector('h4')?.textContent?.toLowerCase() || '';
                
                if (title.includes(searchTerm)) {
                    item.style.display = 'flex';
                } else {
                    item.style.display = 'none';
                }
            });
        });
    }
}

// Real-time updates for statistics
function updateStats() {
    fetch('/api/stats')
        .then(response => response.json())
        .then(data => {
            // Update stat values if elements exist
            Object.keys(data).forEach(key => {
                const element = document.querySelector(`[data-stat="${key}"]`);
                if (element) {
                    animateNumber(element, parseInt(element.textContent) || 0, data[key]);
                }
            });
            
            // Update last update time
            const timeElement = document.querySelector('.last-update');
            if (timeElement) {
                timeElement.textContent = `Last updated: ${new Date().toLocaleTimeString()}`;
            }
        })
        .catch(error => console.log('Stats update failed:', error));
}

// Animate number changes
function animateNumber(element, start, end) {
    const duration = 1000;
    const startTime = performance.now();
    
    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        
        const current = Math.floor(start + (end - start) * progress);
        element.textContent = current;
        
        if (progress < 1) {
            requestAnimationFrame(update);
        }
    }
    
    requestAnimationFrame(update);
}

// Initialize stats updates
function initializeStats() {
    updateStats();
    // Update stats every 30 seconds
    setInterval(updateStats, 30000);
}

// Pagination functionality
let currentPage = 1;
const itemsPerPage = 4;

function initializePagination() {
    const animeCards = document.querySelectorAll('.anime-card');
    const totalItems = animeCards.length;
    const totalPages = Math.ceil(totalItems / itemsPerPage);
    
    console.log(`Found ${totalItems} anime cards, ${totalPages} total pages`);
    
    if (totalItems === 0) {
        console.log('No anime cards found');
        return;
    }
    
    // Show first page immediately
    showPage(1, animeCards, totalPages);
    
    // Add event listeners
    const prevBtn = document.getElementById('prevPage');
    const nextBtn = document.getElementById('nextPage');
    
    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            if (currentPage > 1) {
                showPage(currentPage - 1, animeCards, totalPages);
            }
        });
    }
    
    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            if (currentPage < totalPages) {
                showPage(currentPage + 1, animeCards, totalPages);
            }
        });
    }
}

function showPage(page, animeCards, totalPages) {
    currentPage = page;
    
    // Hide all cards
    animeCards.forEach(card => card.style.display = 'none');
    
    // Show cards for current page
    const startIndex = (page - 1) * itemsPerPage;
    const endIndex = Math.min(startIndex + itemsPerPage, animeCards.length);
    
    for (let i = startIndex; i < endIndex; i++) {
        if (animeCards[i]) {
            animeCards[i].style.display = 'block';
            // Add stagger animation
            animeCards[i].style.animationDelay = `${(i - startIndex) * 0.1}s`;
            animeCards[i].classList.add('fade-in');
        }
    }
    
    // Update pagination controls
    updatePaginationControls(page, totalPages, startIndex + 1, endIndex, animeCards.length);
}

function updatePaginationControls(page, totalPages, startItem, endItem, totalItems) {
    const pageInfo = document.getElementById('pageInfo');
    const currentRange = document.getElementById('currentRange');
    const prevBtn = document.getElementById('prevPage');
    const nextBtn = document.getElementById('nextPage');
    
    if (pageInfo) pageInfo.textContent = `Page ${page} of ${totalPages}`;
    if (currentRange) currentRange.textContent = `${startItem}-${endItem}`;
    if (prevBtn) prevBtn.disabled = page === 1;
    if (nextBtn) nextBtn.disabled = page === totalPages;
}

// Untrack anime function (updated)
function untrackAnime(animeId, title = 'anime') {
    if (!confirm(`Are you sure you want to remove "${title}" from tracking?`)) {
        return;
    }
    
    fetch('/api/untrack', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ anime_id: animeId })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            showToast(`Successfully removed "${title}" from tracking!`, 'success');
            setTimeout(() => location.reload(), 1500);
        } else {
            showToast(`Failed to remove "${title}": ${data.error}`, 'error');
        }
    })
    .catch(error => {
        showToast(`Error removing anime: ${error.message}`, 'error');
    });
}

// Initialize animations
function initializeAnimations() {
    // Add intersection observer for animations
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate__animated', 'animate__fadeInUp');
            }
        });
    });
    
    // Observe all cards
    document.querySelectorAll('.card, .stats-card, .anime-item').forEach(card => {
        observer.observe(card);
    });
}

// Add loading states to buttons
function addLoadingStates() {
    const buttons = document.querySelectorAll('button[data-loading]');
    buttons.forEach(button => {
        button.addEventListener('click', function() {
            const original = this.innerHTML;
            this.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Loading...';
            this.disabled = true;
            
            setTimeout(() => {
                this.innerHTML = original;
                this.disabled = false;
            }, 2000);
        });
    });
}

// Enhanced loading animation
function showLoading(element) {
    if (element) {
        element.innerHTML = '<div class="loading"></div> Loading...';
    }
}

// API request helpers
async function apiRequest(url, method = 'GET', data = null) {
    const options = {
        method,
        headers: {
            'Content-Type': 'application/json',
        }
    };
    
    if (data) {
        options.body = JSON.stringify(data);
    }
    
    try {
        const response = await fetch(url, options);
        const result = await response.json();
        
        if (!response.ok) {
            throw new Error(result.error || 'Request failed');
        }
        
        return result;
    } catch (error) {
        showToast(error.message, 'error');
        throw error;
    }
}

// Initialize everything when DOM loads
document.addEventListener('DOMContentLoaded', function() {
    initializeSearch();
    
    // Update stats every 30 seconds on dashboard
    if (window.location.pathname === '/') {
        updateStats();
        setInterval(updateStats, 30000);
    }
    
    // Add smooth scroll behavior
    document.documentElement.style.scrollBehavior = 'smooth';
    
    // Add loading states to buttons
    const buttons = document.querySelectorAll('.btn');
    buttons.forEach(button => {
        button.addEventListener('click', function() {
            if (!this.disabled) {
                const originalText = this.textContent;
                this.innerHTML = '<div class="loading"></div> Loading...';
                this.disabled = true;
                
                // Re-enable after 3 seconds as fallback
                setTimeout(() => {
                    this.textContent = originalText;
                    this.disabled = false;
                }, 3000);
            }
        });
    });
    
    console.log('🤖 Anime Bot Dashboard loaded successfully!');
});

// Page visibility API for auto-refresh
document.addEventListener('visibilitychange', function() {
    if (!document.hidden && performance.now() > 300000) {
        // Refresh if page was hidden for more than 5 minutes
        location.reload();
    }
});

// Service worker registration for offline support
if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/static/sw.js')
        .then(registration => console.log('SW registered'))
        .catch(error => console.log('SW registration failed'));
}