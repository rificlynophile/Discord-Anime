// Load episode counts dynamically from API
document.addEventListener('DOMContentLoaded', function() {
    // Find all anime cards and load episode counts
    const animeCards = document.querySelectorAll('[data-anime-id]');
    
    animeCards.forEach(card => {
        const animeId = card.getAttribute('data-anime-id');
        const episodeElement = card.querySelector('.episode-count');
        
        if (animeId && episodeElement) {
            // Show loading state
            episodeElement.textContent = 'Loading...';
            
            // Fetch current episode count from API
            fetch(`/api/episodes/${animeId}`)
                .then(response => response.json())
                .then(data => {
                    const episodes = data.current_episodes || 0;
                    episodeElement.textContent = `Episode ${episodes}`;
                })
                .catch(error => {
                    console.error('Error loading episodes:', error);
                    episodeElement.textContent = 'Episode ?';
                });
        }
    });
});