(function (root) {
  'use strict';
  const T = (s, v) => (typeof window !== 'undefined' && window.DS_T
    ? window.DS_T
    : (x, w) => w ? x.replace(/\{(\w+)\}/g, (m, k) => k in w ? w[k] : m) : x)(s, v);
  const SIZES = Object.freeze({portrait: [1080, 1350], landscape: [1200, 630]});
  const ink = '#0F2347', paper = '#FFFEFB', gold = '#C49541';
  const scriptURL = typeof document !== 'undefined' && document.currentScript ? document.currentScript.src : '';
  const stamps = {portrait: 'brand/stamp-share-portrait.png', landscape: 'brand/stamp-share-landscape.png'};
  const stampPromises = {};

  function stamp(size) {
    if (!root.Image || !scriptURL) return Promise.resolve(null);
    if (!stampPromises[size]) stampPromises[size] = new Promise(resolve => {
      const image = new root.Image();
      image.onload = () => resolve(image);
      image.onerror = () => resolve(null);
      image.src = new URL(stamps[size], scriptURL).href;
    });
    return stampPromises[size];
  }

  function wrap(ctx, text, x, y, maxWidth, lineHeight) {
    const words = String(text).split(/\s+/);
    let line = '', lines = 0;
    for (const word of words) {
      const next = line ? line + ' ' + word : word;
      if (line && ctx.measureText(next).width > maxWidth) {
        ctx.fillText(line, x, y + lines++ * lineHeight);
        line = word;
      } else line = next;
    }
    if (line) ctx.fillText(line, x, y + lines++ * lineHeight);
    return lines * lineHeight;
  }

  function drawBrand(ctx, image, width, x, y, markWidth) {
    ctx.fillStyle = paper;
    ctx.font = '700 38px "Atkinson Hyperlegible", Arial, sans-serif';
    ctx.fillText('DrawSight', x, y);
    if (image) {
      const markHeight = markWidth * image.height / image.width;
      ctx.globalAlpha = 0.85;
      ctx.drawImage(image, width - markWidth - x, y - 52, markWidth, markHeight);
      ctx.globalAlpha = 1;
    }
  }

  function paint(canvas, width, height, image, data, label, options) {
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas 2D is unavailable.');
    const margin = width === 1080 ? 72 : 68;
    ctx.fillStyle = ink;
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = gold;
    ctx.fillRect(margin, 76, 80, 7);
    const markWidth = width === 1080 ? 294 : 220;
    drawBrand(ctx, image, width, margin, 147, markWidth);
    ctx.fillStyle = paper;
    const portrait = height === 1350;
    ctx.font = `700 ${portrait ? 30 : 26}px "Atkinson Hyperlegible", Arial, sans-serif`;
    ctx.fillText(label, margin, portrait ? 315 : 215, width - markWidth - margin * 3);

    let y = portrait ? 435 : 270;
    ctx.font = `400 ${portrait ? 34 : 26}px "Atkinson Hyperlegible", Arial, sans-serif`;
    y += wrap(ctx, data.stream, margin, y, width - (portrait ? margin * 2 : markWidth + margin * 3), portrait ? 44 : 34);
    y += portrait ? 70 : 28;
    ctx.fillStyle = '#D9C08C';
    ctx.font = `700 ${portrait ? 28 : 23}px "Atkinson Hyperlegible", Arial, sans-serif`;
    ctx.fillText(T('DrawSight range'), margin, y);
    y += portrait ? 84 : 56;
    ctx.fillStyle = paper;
    ctx.font = `700 ${portrait ? 72 : 52}px "Atkinson Hyperlegible", Arial, sans-serif`;
    ctx.fillText(`${data.low}–${data.high}`, margin, y);
    y += portrait ? 84 : 48;

    if (Number.isFinite(data.actual)) {
      ctx.fillStyle = '#D9C08C';
      ctx.font = '700 28px "Atkinson Hyperlegible", Arial, sans-serif';
      ctx.fillText(T('IRCC cutoff'), margin, y);
      y += portrait ? 62 : 38;
      ctx.fillStyle = paper;
      ctx.font = `700 ${portrait ? 52 : 38}px "Atkinson Hyperlegible", Arial, sans-serif`;
      ctx.fillText(String(data.actual), margin, y);
      y += portrait ? 72 : 40;
    }

    if (options.includeScore && Number.isFinite(data.score)) {
      ctx.fillStyle = paper;
      ctx.font = `700 ${portrait ? 38 : 25}px "Atkinson Hyperlegible", Arial, sans-serif`;
      ctx.fillText(T('Your CRS score: {score}', {score: data.score}), margin, y);
      y += portrait ? 68 : 34;
      const O = root.DSOdds;
      if (O && data.scorecard) {
        const chance = O.odds(data.scorecard, data.type, data.score,
          {low: data.low, high: data.high, mid: data.cutoff, p80: data.p80});
        if (chance.mode === 'percent') {
          ctx.fillStyle = '#D9C08C';
          ctx.font = `400 ${portrait ? 28 : 20}px "Atkinson Hyperlegible", Arial, sans-serif`;
          y += wrap(ctx, `${chance.text}. ${chance.label}`, margin, y, width - margin * 2, portrait ? 38 : 26);
        }
      }
    }

    ctx.fillStyle = '#D9C08C';
    ctx.font = '400 25px "Atkinson Hyperlegible", Arial, sans-serif';
    const footerY = portrait ? 1175 : 570;
    ctx.fillText(T('Data as of {date}', {date: data.date}), margin, footerY);
    ctx.fillStyle = paper;
    ctx.font = '700 24px "Atkinson Hyperlegible", Arial, sans-serif';
    ctx.fillText(T('DrawSight estimate, not IRCC'), margin, footerY + (portrait ? 45 : 35));
    if (portrait) {
      ctx.fillStyle = '#D9C08C';
      ctx.font = '400 21px "Atkinson Hyperlegible", Arial, sans-serif';
      ctx.fillText('expressentrydrawsight.com', margin, footerY + 83);
    }
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', T('PNG preview: {stream}, {low} to {high}. {label}.',
      {stream: data.stream, low: data.low, high: data.high, label}));
    return canvas;
  }

  async function renderSightline(canvas, data, options = {}) {
    if (!data || !Number.isFinite(data.low) || !Number.isFinite(data.high)) throw new Error('A saved estimate is not available.');
    const [width, height] = SIZES[options.size] || SIZES.portrait;
    return paint(canvas, width, height, await stamp(height === 1350 ? 'portrait' : 'landscape'), data, T('Share my Sightline'), options);
  }

  async function renderReceipt(canvas, data, options = {}) {
    if (!data || !Number.isFinite(data.actual) || !Number.isFinite(data.low) || !Number.isFinite(data.high)) {
      throw new Error('A scored round receipt is not available.');
    }
    const [width, height] = SIZES[options.size] || SIZES.portrait;
    const receipt = Object.assign({}, data, {
      stream: T('Round #{round} · {stream}', {round: data.round, stream: data.stream}),
      low: data.low,
      high: data.high,
    });
    const canvasResult = paint(canvas, width, height, await stamp(height === 1350 ? 'portrait' : 'landscape'), receipt, T('Forecast range vs IRCC cutoff'), options);
    canvas.setAttribute('aria-label', T('Round #{round}: saved range {low} to {high}, IRCC cutoff {actual}.',
      {round: data.round, low: data.low, high: data.high, actual: data.actual}));
    return canvasResult;
  }

  function download(canvas, filename) {
    return new Promise((resolve, reject) => {
      canvas.toBlob(blob => {
        if (!blob) return reject(new Error('PNG export is unavailable.'));
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        resolve();
      }, 'image/png');
    });
  }

  function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  }

  function receiptFromScorecard(scorecard, round, type, date, stream) {
    const saved = (scorecard && scorecard.live || []).find(r =>
      String(r.round) === String(round) && r.type === type && r.date === date);
    if (!saved || !Number.isFinite(saved.actual) || !Number.isFinite(saved.low) ||
        !Number.isFinite(saved.high) || saved.low > saved.high ||
        typeof saved.made_at !== 'string' || !/^\d{4}-\d{2}-\d{2}/.test(saved.made_at) ||
        saved.made_at.slice(0, 10) >= saved.date) return null;
    return {round: saved.round, type: saved.type, stream, date: saved.date,
      actual: saved.actual, low: saved.low, high: saved.high};
  }

  function open(data, kind) {
    const dialog = document.createElement('dialog');
    const isReceipt = kind === 'receipt';
    const canvas = document.createElement('canvas');
    canvas.className = 'share-card-preview';
    canvas.textContent = T('Canvas preview unavailable.');
    const closeLabel = T('Close');
    dialog.className = 'share-card-dialog';
    dialog.setAttribute('aria-labelledby', 'share-card-title');
    dialog.innerHTML = `<form method="dialog"><button class="share-card-close" aria-label="${escapeHTML(closeLabel)}">${escapeHTML(closeLabel)}</button></form>
      <h2 id="share-card-title">${escapeHTML(isReceipt ? T('Share round receipt') : T('Share my Sightline'))}</h2>
      <label for="share-card-size">${escapeHTML(T('Card size'))}</label>
      <select id="share-card-size"><option value="portrait">1080 × 1350</option><option value="landscape">1200 × 630</option></select>
      ${isReceipt ? '' : `<label class="share-card-toggle"><input id="share-card-score" type="checkbox"> ${escapeHTML(T('Show my score on this card'))}</label>`}
      <div class="share-card-canvas"></div><p class="small muted" role="status" aria-live="polite"></p>
      <div class="share-card-actions"><button type="button" class="btn primary" data-download>${escapeHTML(T('Download PNG'))}</button></div>`;
    dialog.querySelector('.share-card-canvas').append(canvas);
    document.body.append(dialog);
    const size = dialog.querySelector('#share-card-size');
    const score = dialog.querySelector('#share-card-score');
    const status = dialog.querySelector('[role=status]');
    const render = async () => {
      status.textContent = T('Creating a card on this device. No score or profile is uploaded.');
      try {
        if (isReceipt) await renderReceipt(canvas, data, {size: size.value});
        else await renderSightline(canvas, data, {size: size.value, includeScore: !!score.checked});
        status.textContent = T('Preview ready. This card stays on your device until you download it.');
      } catch (error) {
        status.textContent = T('Could not create the card: {reason}', {reason: error.message});
      }
    };
    size.addEventListener('change', render);
    if (score) score.addEventListener('change', render);
    dialog.querySelector('[data-download]').addEventListener('click', async () => {
      try {
        await download(canvas, isReceipt ? `drawsight-round-${data.round}.png` : 'drawsight-sightline.png');
        status.textContent = T('PNG downloaded. Nothing was uploaded.');
      } catch (error) {
        status.textContent = T('Could not download the PNG: {reason}', {reason: error.message});
      }
    });
    dialog.addEventListener('close', () => dialog.remove(), {once: true});
    dialog.showModal();
    dialog.querySelector('.share-card-close').focus();
    render();
  }

  function init() {
    stamp('portrait');
    stamp('landscape');
    document.addEventListener('click', event => {
      const receiptButton = event.target.closest('[data-share-receipt]');
      if (!receiptButton || !root.DSShare || !root.DSShare.receipt) return;
      const receipt = root.DSShare.receipt(receiptButton.dataset.shareReceipt, receiptButton.dataset.shareType, receiptButton.dataset.shareDate);
      if (receipt) open(receipt, 'receipt');
    });
  }

  const api = {SIZES, renderSightline, renderReceipt, receiptFromScorecard, download, open};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else {
    root.DSShareCard = api;
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once: true});
    else init();
  }
})(typeof window !== 'undefined' ? window : globalThis);
