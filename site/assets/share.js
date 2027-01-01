(function () {
  'use strict';
  const {T = (s, v) => v ? s.replace(/\{(\w+)\}/g, (m, k) => k in v ? v[k] : m) : s} = (typeof window !== 'undefined' && window.DS) || {};
  const button = document.getElementById('share-site');
  const status = document.getElementById('share-status');
  if (!button || !status) return;

  button.textContent = T('Share my Sightline');
  button.classList.add('primary');
  button.hidden = false;
  const calendar = button.parentElement.querySelector('a:not(.small)');
  if (calendar) {
    const fullCalendarLabel = T('Add rounds to your calendar');
    const media = window.matchMedia && window.matchMedia('(max-width: 760px)');
    calendar.classList.add('share-calendar');
    calendar.setAttribute('aria-label', fullCalendarLabel);
    const setCalendarLabel = () => { calendar.textContent = media && media.matches ? T('Calendar') : fullCalendarLabel; };
    setCalendarLabel();
    if (media && media.addEventListener) media.addEventListener('change', setCalendarLabel);
  }
  button.addEventListener('click', async () => {
    status.textContent = '';
    const data = window.DSShare && window.DSShare.sightline && window.DSShare.sightline();
    if (window.DSShareCard) {
      if (data) window.DSShareCard.open(data, 'sightline');
      else status.textContent = T('Your estimate is not ready yet. Try again shortly.');
      return;
    }
    const url = 'https://expressentrydrawsight.com/';
    if (navigator.share) {
      try {
        await navigator.share({
          title: 'DrawSight',
          text: T('Independent Express Entry draw results and forecasts.'),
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
        status.textContent = T('Link copied.');
        return;
      } catch (error) {
        console.error('Could not copy the sharing link:', error.name);
      }
    }
    status.textContent = T('Copy this link: {url}', {url});
  });
})();
