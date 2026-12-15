(function () {
  'use strict';
  const button = document.getElementById('share-site');
  const status = document.getElementById('share-status');
  if (!button || !status) return;

  const url = 'https://expressentrydrawsight.com/';
  button.hidden = false;
  button.addEventListener('click', async () => {
    status.textContent = '';
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'DrawSight',
          text: 'Independent Express Entry draw results and forecasts.',
          url,
        });
        return;
      } catch (error) {
        if (error.name === 'AbortError') return;
      }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(url);
        status.textContent = 'Link copied.';
        return;
      } catch (error) {
        console.error('Could not copy the sharing link:', error.name);
      }
    }
    status.textContent = `Copy this link: ${url}`;
  });
})();
