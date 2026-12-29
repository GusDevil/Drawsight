/* Page renderers. Each returns a promise. Uses window.DS helpers from app.js. */
(function () {
  'use strict';
  const {simNote, esc, data, store, fmtDate, fmtRange, pct, n0, n1, D, addDays, ruler, lineChart, barsChart, adSlot, explainType, pInvitedRound, pInvited, typeName, confLabel, DAYS, $, $$, wireTabs} = window.DS;
  const P = window.PAGES = window.PAGES || {};
  const you = () => { const s = store.get('score', null); if (s && s.total) return s.total; const q = store.get('quick_score', null); return q > 0 ? q : null; };
  const youCats = () => store.get('cats', null);
  if (typeof document !== 'undefined') /* no document in the Node test VMs */ document.addEventListener('change', ev => { if (ev.target && ev.target.id === 'hc-pdate') { store.set('profile_date', ev.target.value || null); location.reload(); } });
  // can the saved profile be invited in this round type? null = no profile saved
  const eligibleFor = t => {
    const cats = youCats(); const prof = store.get('profile', null);
    if (!cats || !prof) return null;
    if (t === 'PNP') return !!prof.pnp;
    if (t === 'General') return true;
    return cats.includes(t);
  };
  P.eligibleFor = eligibleFor;

  function readinessDateAfterYears(value, years) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value || '');
    if (!match) return '';
    const year = Number(match[1]), month = Number(match[2]), day = Number(match[3]);
    const targetYear = year + years;
    const maxDay = new Date(Date.UTC(targetYear, month, 0)).getUTCDate();
    const sourceMaxDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
    if (month < 1 || month > 12 || day < 1 || day > sourceMaxDay) return '';
    return `${targetYear}-${String(month).padStart(2, '0')}-${String(Math.min(day, maxDay)).padStart(2, '0')}`;
  }
  function readinessDaysUntil(value, today) {
    const parse = date => {
      const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date || '');
      if (!match) return NaN;
      const [year, month, day] = match.slice(1).map(Number);
      const time = Date.UTC(year, month - 1, day);
      const normalized = new Date(time);
      return normalized.getUTCFullYear() === year && normalized.getUTCMonth() === month - 1 && normalized.getUTCDate() === day ? time : NaN;
    };
    const target = parse(value), current = parse(today);
    return Number.isFinite(target) && Number.isFinite(current) ? Math.round((target - current) / 86400000) : null;
  }
  function cecQualifyingHours(periods) {
    let total = 0;
    for (const period of periods) {
      const weeks = Number(period.weeks), hours = Number(period.hoursPerWeek);
      if (!Number.isFinite(weeks) || !Number.isFinite(hours) || weeks < 0 || weeks > 156 || hours < 0 || hours > 168) return null;
      total += Math.min(hours, 30) * weeks;
    }
    return total;
  }
  const proofFundsAmounts = [15263, 19001, 23360, 28362, 32168, 36280, 40392];
  function proofFundsAmount(familySize) {
    if (!Number.isInteger(familySize) || familySize < 1 || familySize > 99) return null;
    return familySize <= 7 ? proofFundsAmounts[familySize - 1] : proofFundsAmounts[6] + (familySize - 7) * 4112;
  }
  function proofFundsRequirement(program, authorizedToWork, hasValidOffer) {
    if (program === 'CEC') return 'not-required';
    if (program === 'FSW' || program === 'FST') return authorizedToWork && hasValidOffer ? 'exception-may-apply' : 'required';
    return 'unknown';
  }
  P.readinessDateAfterYears = readinessDateAfterYears;
  P.readinessDaysUntil = readinessDaysUntil;
  P.cecQualifyingHours = cecQualifyingHours;
  P.proofFundsAmount = proofFundsAmount;
  P.proofFundsRequirement = proofFundsRequirement;
  P.readiness = async function () {
    const form = $('#readiness-form');
    if (!form) return;
    const checks = $$('[data-check]', form), dates = $$('[data-date]', form);
    const progress = $('#readiness-progress'), status = $('#readiness-status');
    const key = 'ds_readiness_v1';
    const dateGuidance = new Map(dates.map(input => {
      const output = $(`[data-date-status="${input.dataset.date}"]`, form);
      return [input.dataset.date, output ? output.textContent : ''];
    }));
    const saved = {checks: {}, dates: {}};
    const validDate = value => value === '' || readinessDaysUntil(value, value) === 0;
    let storageError = '';
    const setStatus = (message, error) => {
      status.textContent = message;
      status.className = error ? 'small alert' : 'small muted';
    };
    try {
      const raw = window.localStorage.getItem(key);
      if (raw !== null) {
        const parsed = JSON.parse(raw);
        if (!parsed || parsed.version !== 1 || !parsed.checks || !parsed.dates) throw new Error('Saved checklist has an unsupported format.');
        checks.forEach(input => {
          if (typeof parsed.checks[input.dataset.check] === 'boolean') {
            saved.checks[input.dataset.check] = parsed.checks[input.dataset.check];
            input.checked = saved.checks[input.dataset.check];
          }
        });
        dates.forEach(input => {
          const value = parsed.dates[input.dataset.date];
          if (typeof value === 'string' && validDate(value)) {
            saved.dates[input.dataset.date] = value;
            input.value = value;
          }
        });
      }
    } catch (error) {
      storageError = error.message || 'Browser storage is unavailable.';
      setStatus(`Could not load a saved checklist: ${storageError} You can still use the page, but saved progress may not be available.`, true);
    }
    const dateText = value => {
      const [year, month, day] = value.split('-').map(Number);
      return new Intl.DateTimeFormat('en-CA', {dateStyle: 'long'}).format(new Date(year, month - 1, day));
    };
    const todayText = () => {
      const now = new Date();
      return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
    };
    const updateDates = () => dates.forEach(input => {
      const output = $(`[data-date-status="${input.dataset.date}"]`, form);
      if (!output) return;
      if (!input.value) {
        output.textContent = dateGuidance.get(input.dataset.date) || '';
        return;
      }
      if (!validDate(input.value)) {
        output.textContent = 'Enter a valid calendar date.';
        return;
      }
      if (input.dataset.date === 'ita') {
        const days = readinessDaysUntil(input.value, todayText());
        output.textContent = days < 0 ? `The date you entered has passed. Check your IRCC account for the current instructions.` :
          days === 0 ? 'The date you entered is today. Check your IRCC account for the exact deadline and time.' :
          `${days} days until the date you entered. Check your IRCC account for the exact deadline and time.`;
        return;
      }
      const years = input.dataset.date === 'profile' ? 1 : input.dataset.date === 'language' ? 2 : 5;
      const due = readinessDateAfterYears(input.value, years);
      const days = readinessDaysUntil(due, todayText());
      const label = input.dataset.date === 'profile' ? '12-month profile-expiry reminder' :
        input.dataset.date === 'language' ? 'two-year language-result reminder' : 'five-year ECA reminder';
      output.textContent = `${label}: ${dateText(due)}${days < 0 ? ' (date has passed)' : days === 0 ? ' (today)' : ` (${days} days away)`}. Approximate only; verify current validity and dates with IRCC.`;
    });
    const updateProgress = () => {
      const done = checks.filter(input => input.checked).length;
      progress.textContent = `${done} of ${checks.length} checklist items marked complete.`;
    };
    const save = () => {
      const state = {version: 1, checks: {}, dates: {}};
      checks.forEach(input => { state.checks[input.dataset.check] = input.checked; });
      dates.forEach(input => { state.dates[input.dataset.date] = validDate(input.value) ? input.value : ''; });
      try {
        window.localStorage.setItem(key, JSON.stringify(state));
        storageError = '';
        setStatus('Saved in this browser only. These details are not sent to DrawSight.', false);
      } catch (error) {
        storageError = error.message || 'Browser storage is unavailable.';
        setStatus(`Could not save this checklist in your browser: ${storageError}`, true);
      }
      updateProgress();
      updateDates();
    };
    checks.forEach(input => input.addEventListener('change', save));
    dates.forEach(input => input.addEventListener('change', save));
    const clear = $('#readiness-clear');
    if (clear) clear.addEventListener('click', () => {
      try {
        window.localStorage.removeItem(key);
        checks.forEach(input => { input.checked = false; });
        dates.forEach(input => { input.value = ''; });
        storageError = '';
        setStatus('Checklist cleared from this browser.', false);
        updateProgress();
        updateDates();
      } catch (error) {
        setStatus(`Could not clear this checklist from your browser: ${error.message || 'Browser storage is unavailable.'}`, true);
      }
    });
    const workResult = $('#cec-work-result');
    const workPeriods = $$('[data-cec-period]');
    if (workResult && workPeriods.length) {
      const updateWorkHours = () => {
        const periods = [];
        for (const row of workPeriods) {
          const weeksInput = $('[data-cec-weeks]', row), hoursInput = $('[data-cec-hours]', row);
          const weeksBlank = !weeksInput.value, hoursBlank = !hoursInput.value;
          if (weeksBlank && hoursBlank) continue;
          if (weeksBlank || hoursBlank) {
            workResult.textContent = 'Enter both weeks and combined hours per week for each period, or leave both blank.';
            return;
          }
          periods.push({weeks: Number(weeksInput.value), hoursPerWeek: Number(hoursInput.value)});
        }
        if (!periods.length) {
          workResult.textContent = 'Enter one or more periods to estimate hours toward IRCC\'s 1,560-hour reference.';
          return;
        }
        const total = cecQualifyingHours(periods);
        if (total === null) {
          workResult.textContent = 'Use weeks from 0 to 156 and combined hours per week from 0 to 168.';
          return;
        }
        const counted = Math.min(total, 1560);
        const remaining = Math.max(0, 1560 - counted);
        workResult.textContent = `Estimated countable hours: ${counted.toLocaleString('en-CA', {maximumFractionDigits: 1})} of 1,560 reference hours${remaining ? `; about ${remaining.toLocaleString('en-CA', {maximumFractionDigits: 1})} more to reach that reference` : '; at or above that reference'}. IRCC caps countable work at 30 hours per week. This is not an eligibility decision.`;
      };
      workPeriods.forEach(row => $$('[data-cec-weeks], [data-cec-hours]', row).forEach(input =>
        input.addEventListener('input', updateWorkHours)));
      updateWorkHours();
    }
    const fundsProgram = $('#funds-program'), familySize = $('#funds-family-size');
    const fundsAuthorized = $('#funds-authorized'), fundsJobOffer = $('#funds-job-offer'), fundsResult = $('#funds-result');
    if (fundsProgram && familySize && fundsAuthorized && fundsJobOffer && fundsResult) {
      const updateFunds = () => {
        const requirement = proofFundsRequirement(fundsProgram.value, fundsAuthorized.checked, fundsJobOffer.checked);
        if (requirement === 'unknown') {
          fundsResult.textContent = 'Select your Express Entry program. If you are unsure, review IRCC program eligibility before relying on this checker.';
        } else if (requirement === 'not-required') {
          fundsResult.textContent = 'IRCC says Canadian Experience Class applicants do not need to show proof of funds. Confirm the current instructions for your situation.';
        } else if (requirement === 'exception-may-apply') {
          fundsResult.textContent = 'IRCC says the proof-of-funds exception may apply when you are authorized to work in Canada and have a valid job offer. Verify that both conditions and all current instructions apply to you.';
        } else {
          const size = Number(familySize.value);
          const amount = proofFundsAmount(size);
          fundsResult.textContent = amount === null
            ? 'Enter a whole-number family size from 1 to 99.'
            : `The IRCC table lists ${amount.toLocaleString('en-CA')} CAD for a family size of ${size}. Verify the current amount and rules on IRCC’s page before relying on it.`;
        }
      };
      [fundsProgram, familySize].forEach(input => input.addEventListener('input', updateFunds));
      [fundsProgram, familySize, fundsAuthorized, fundsJobOffer].forEach(input => input.addEventListener('change', updateFunds));
      updateFunds();
    }
    if (!storageError) setStatus('Ready. Changes are saved only in this browser.', false);
    updateProgress();
    updateDates();
  };

  // size explorer: cutoff for any round size, interpolated on log size between the sizes the models forecast
  function cutAtSize(rows, z) {
    const r = rows.filter(x => x.size && x.cutoff != null).sort((a, b) => a.size - b.size);
    if (r.length < 2) return null;
    const lx = Math.log(z);
    let i = r.findIndex(x => x.size >= z);
    let a, b, note = '';
    if (i === -1) { a = r[r.length - 2]; b = r[r.length - 1]; note = 'outside'; }
    else if (i === 0) { if (r[0].size === z) return Object.assign({}, r[0], {note: ''}); a = r[0]; b = r[1]; note = 'outside'; }
    else { a = r[i - 1]; b = r[i]; }
    const t = (lx - Math.log(a.size)) / (Math.log(b.size) - Math.log(a.size));
    const f = k => a[k] + t * (b[k] - a[k]);
    return {size: z, cutoff: f('cutoff'), low: Math.floor(f('low')), high: Math.ceil(f('high')), u: a.u, note, minSize: r[0].size, maxSize: r[r.length - 1].size};
  }
  P.cutAtSize = cutAtSize;
  function sizeExplorer(id, rows, typeLabel, typeId) {
    const r = rows.filter(x => x.size && x.cutoff != null);
    if (r.length < 2) return `<p class="small muted">Not enough rounds of this type to estimate how size changes the cutoff, so only the most common size is shown.</p>`;
    const lo = Math.min(...r.map(x => x.size)), hi = Math.max(...r.map(x => x.size));
    const start = r.reduce((best, x) => (x.p_size || 0) > (best.p_size || 0) ? x : best, r[Math.floor(r.length / 2)]).size;
    return `<div class="panel" style="margin-top:10px" data-explorer="${esc(id)}" data-type="${esc(typeId || '')}">
      <label for="sz-${esc(id)}"><b>Try a round size</b> for ${esc(typeLabel)}</label>
      <div class="grid2"><input id="sz-${esc(id)}" type="number" inputmode="numeric" min="100" max="15000" step="100" value="${start}">
      <input type="range" min="${Math.max(100, Math.round(lo / 2 / 100) * 100)}" max="${Math.round(hi * 1.5 / 100) * 100}" step="100" value="${start}" aria-label="Round size slider"></div>
      <div class="sz-out" aria-live="polite" style="margin-top:10px"></div></div>`;
  }
  function wireExplorers(root, rowsById) {
    $$('[data-explorer]', root).forEach(box => {
      const rows = rowsById[box.dataset.explorer]; if (!rows) return;
      const num = box.querySelector('input[type=number]'), rng = box.querySelector('input[type=range]'), out = box.querySelector('.sz-out');
      const draw = z => {
        z = Math.max(100, Math.min(15000, Math.round(+z || 0)));
        const c = cutAtSize(rows, z); if (!c) return;
        const y = eligibleFor(box.dataset.type) === false ? null : you();
        out.innerHTML = `<div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap"><div><div class="muted small">Projected cutoff at ${n0(z)}</div><div class="chance num">${n0(c.cutoff)} <small>likely ${c.low}–${c.high}</small></div></div>
          ${y ? `<div><div class="muted small">Your chance at this size</div><div class="chance num">${pct(pInvited(y, c))}</div></div>` : ''}</div>
          <div class="ruler">${ruler(c, y)}</div>${c.note === 'outside' ? `<p class="small" style="color:var(--forecast)">${n0(z)} is outside the sizes the models ran (${n0(c.minSize)} to ${n0(c.maxSize)}). The number is a straight-line extension and less reliable.</p>` : ''}`;
      };
      num.addEventListener('input', () => { rng.value = num.value; draw(num.value); });
      rng.addEventListener('input', () => { num.value = rng.value; draw(rng.value); });
      draw(num.value);
    });
  }
  P.sizeExplorer = sizeExplorer; P.wireExplorers = wireExplorers;

  function mostLikelyRow(rows, typical) {
    if (!rows || !rows.length) return null;
    const withP = rows.filter(r => r.p_size != null);
    if (withP.length) return withP.reduce((a, b) => b.p_size > a.p_size ? b : a);
    const t = typical || 3000;
    return rows.reduce((a, b) => Math.abs(Math.log(b.size / t)) < Math.abs(Math.log(a.size / t)) ? b : a);
  }
  function rankedForecastModels(f, typeId, context) {
    context = context || {};
    const models = (f && Array.isArray(f.models) ? f.models : []).filter(m => m && typeof m === 'object').map(m => Object.assign({}, m));
    const published = context.forecasts && context.forecasts.types && context.forecasts.types[typeId];
    const reference = published && published.next;
    const shadow = context.challenger;
    const size = f && (f.models_size || (mostLikelyRow(f.rows || [], f.typical_size) || {}).size);
    const currentRow = f && (f.rows || []).find(r => r.size === size);
    const referenceRow = reference && (reference.rows || []).find(r => r.size === size);
    const sameForecast = reference && f.date === reference.date && currentRow && referenceRow &&
      currentRow.cutoff === referenceRow.cutoff;
    const candidates = shadow && shadow.schema_version === 1 && context.forecasts &&
      shadow.site_generated_at === context.forecasts.generated_at_utc && sameForecast &&
      shadow.categories && shadow.categories[typeId];
    const alternative = Array.isArray(candidates) && candidates.find(r => r && r.size === size);
    if (alternative && Number.isFinite(alternative.cutoff)) {
      models.push({family: 'Experimental challenger', challenger: true, value: alternative.cutoff, margin: null,
        low: alternative.low, high: alternative.high, note: 'Experimental; future accuracy and range coverage are unverified.'});
    } else if (Array.isArray(candidates) && candidates.some(r => r && Number.isFinite(r.cutoff))) {
      models.push({family: 'Experimental challenger', value: null, margin: null, note: 'Not available at this invitation size.'});
    }

    const sc = context.scorecard;
    const evidence = new Map();
    if (sc && Array.isArray(sc.live) && sc.models_by_round) {
      for (const model of models) {
        const byRound = new Map();
        if (model.source || model.challenger) for (const round of sc.live) {
          if (!round || round.type !== typeId || !/^\d{4}-\d{2}-\d{2}$/.test(round.date) || !Number.isFinite(round.size)) continue;
          if (model.challenger) {
            const records = context.challengerRecord && context.challengerRecord.rounds;
            const match = Array.isArray(records) && records.find(r => r && r.status === 'scored' &&
              String(r.round) === String(round.round) && r.type === round.type && r.date === round.date &&
              r.size === round.size && r.actual === round.actual && Number.isFinite(r.challenger_error) &&
              /^\d{4}-\d{2}-\d{2}(?:T|$)/.test(r.generated_at) && r.generated_at.slice(0, 10) < round.date);
            if (match) byRound.set(String(round.round), Math.abs(match.challenger_error));
            continue;
          }
          const entries = sc.models_by_round[String(round.round)];
          const matches = (Array.isArray(entries) ? entries : []).filter(m =>
            m && m.source === model.source && !m.baseline && m.conditional_scenario === false && /^\d{4}-\d{2}-\d{2}(?:T|$)/.test(m.made_at) &&
            String(m.made_at).slice(0, 10) < round.date &&
            (m.size_used === 'any' || Number(m.size_used) === round.size) && Number.isFinite(m.error));
          if (matches.length) {
            matches.sort((a, b) => String(b.made_at).localeCompare(String(a.made_at)));
            byRound.set(String(round.round), Math.abs(matches[0].error));
          }
        }
        evidence.set(model, byRound);
      }
    }
    const eligible = models.filter(m => evidence.has(m) && evidence.get(m).size >= 3);
    const common = eligible.length >= 2 ? [...evidence.get(eligible[0]).keys()]
      .filter(round => eligible.every(m => evidence.get(m).has(round))) : [];
    if (common.length >= 3) {
      for (const m of eligible) {
        m.live_n = common.length;
        m.live_mae = common.reduce((sum, round) => sum + evidence.get(m).get(round), 0) / common.length;
      }
    }
    return models.sort((a, b) => (a.live_mae == null) - (b.live_mae == null) ||
      (a.live_mae == null ? 0 : a.live_mae - b.live_mae));
  }
  P.rankedForecastModels = rankedForecastModels;
  function modelConfidence(m) {
    return m.live_mae == null ? '' : `Confidence: limited live evidence; ${n1(m.live_mae)} point average miss over ${n0(m.live_n)} comparable rounds`;
  }
  function modelMargin(m) {
    if (m.margin != null) return '±' + n1(m.margin);
    if (m.low != null && m.high != null) return `${n1(m.low)}–${n1(m.high)} range`;
    return 'not available';
  }
  function modelTable(f, typeId, context) {
    const ms = rankedForecastModels(f, typeId, context);
    if (!ms.length) return '';
    return `<div class="mtable"><div class="mhead"><span>Model, at ${n0(f.models_size || (mostLikelyRow(f.rows || [], f.typical_size) || {}).size)} invited</span><span>Cutoff</span><span>Margin</span></div>` + ms.map(m => `<div class="mline${m.headline ? ' head' : ''}">
      <span class="mname">${esc(m.family)}${m.headline ? ' <span class="muted" style="font-weight:400">(headline)</span>' : ''}</span><span class="mval num">${m.value == null ? '—' : n1(m.value)}</span><span class="mmarg num">${esc(modelMargin(m))}</span>
      <span class="hint">${esc([modelConfidence(m), m.basis ? `margin from ${m.basis}` : '', m.note || ''].filter(Boolean).join('; '))}</span></div>`).join('') + `<div class="hint" style="margin-top:2px">Ranked by average absolute miss on the same live rounds and actual invitation sizes; challenger results can include estimates between saved sizes. At least three comparable rounds are needed. Unranked models follow. Results may include earlier model versions. Margins use historical errors or assumptions, not guaranteed coverage.</div></div>`;
  }
  P.modelTable = modelTable;
  function modelsBeside(e, context) { return modelTable(e.forecast, e.type, context); }
  // cutoff adjuster: slide a cutoff, see the chance IRCC's cutoff lands at or below it (averaged over likely round sizes)
  function adjuster(id, rows, top) {
    const lo = Math.floor((top.low - 15) / 5) * 5, hi = Math.ceil((top.high + 15) / 5) * 5;
    const start = you() && you() >= lo && you() <= hi ? you() : Math.round(top.cutoff);
    return `<div class="adjuster" data-adj="${esc(id)}"><label class="small" for="adj-${esc(id)}" style="margin:0">Try a cutoff: slide to see the chance IRCC's cutoff is at or below it</label>
      <input id="adj-${esc(id)}" type="range" min="${lo}" max="${hi}" step="1" value="${start}"><div class="adj-out" aria-live="polite"></div></div>`;
  }
  function wireAdjusters(root, rowsById, topById) {
    $$('[data-adj]', root).forEach(box => {
      const id = box.dataset.adj, rows = rowsById[id], top = topById[id]; if (!rows || !top) return;
      const inp = box.querySelector('input'), out = box.querySelector('.adj-out'), rul = root.querySelector(`[data-ruler="${id}"]`);
      const lo = +inp.min, hi = +inp.max;
      const y0 = rul ? (rul.dataset.you ? +rul.dataset.you : null) : null;
      const draw = () => {
        const v = +inp.value;
        const p = rows.some(r => r.p_size != null) ? pInvitedRound(v + 0.0, rows) : pInvited(v, top);
        const avg = rows.some(r => r.p_size != null);
        out.innerHTML = `Chance the cutoff is <b class="num">${v}</b> or lower: <b class="num">${pct(p)}</b>. Above ${v}: ${pct(1 - p)}.${avg ? ' <span class="muted">Averaged over the likely round sizes, so smaller rounds with higher cutoffs count too.</span>' : ''}`;
        if (rul) rul.innerHTML = ruler(top, rul.dataset.you ? +rul.dataset.you : null, {test: v});
      };
      inp.addEventListener('input', draw); draw();
    });
  }
  P.adjuster = adjuster; P.wireAdjusters = wireAdjusters;
  function forecastRow(e, week, hc, idx, chanceLabel = 'this week', context) {
    const rows = (e.forecast && e.forecast.rows) || [];
    const top = mostLikelyRow(rows, e.forecast && e.forecast.typical_size); const el = eligibleFor(e.type); const y = el === false ? null : you();
    const pY = y && rows.length ? (rows.some(r => r.p_size != null) ? pInvitedRound(y, rows) : pInvited(y, top)) : null;
    const id = 'x' + idx;
    return `<div class="row reveal">
      <div class="name">${esc(typeName(e.type))}<small>${top ? (top.p_size != null ? `Most likely size ${n0(top.size)}` : `Typical size ${n0(top.size)}`) : 'No cutoff forecast'}</small></div>
      <div><div class="chance num">${pct(e.p_now)}<small>chance ${esc(chanceLabel)}${week && week.in_progress && e.p_before_week !== e.p_now ? `, was ${pct(e.p_before_week)}` : ''}</small></div><div class="meter"><i style="width:${Math.round(e.p_now * 100)}%"></i></div></div>
      <div class="ruler-cell">${top ? `<div class="small"><b class="num">Most likely ${n0(top.cutoff)}</b> <span class="muted num">likely range ${top.low}–${top.high} if ${n0(top.size)} are invited${e.forecast.values_for ? `, computed for ${esc(fmtDate(e.forecast.values_for))}` : ''}</span>${pY != null ? `<br><span style="color:var(--you)">Your chance if it runs: <b>${pct(pY)}</b></span>` : el === false ? `<br><span class="muted">Your profile doesn't look eligible for this round type.</span>` : ''}</div>${modelsBeside(e, context)}<div class="ruler" data-ruler="${id}" ${y != null ? `data-you="${y}"` : ''}>${ruler(top, y)}</div>${adjuster(id, rows, top)}` : '<span class="muted small">No cutoff forecast is currently available.</span>'}</div>
      <div style="display:flex;flex-direction:column;gap:6px;align-items:flex-end"><span class="conf ${esc(e.confidence)}">${esc(confLabel(e.confidence))}</span>
        <button class="btn quiet" aria-expanded="false" aria-controls="${id}" data-toggle="${id}">How we got this</button></div>
    </div><div class="detail" id="${id}" hidden>${explainType(e, week, {hc})}${rows.length > 1 ? sizeExplorer(id, rows, typeName(e.type), e.type) : ''}</div>`;
  }
  function wireToggles(root) {
    $$('[data-toggle]', root).forEach(b => b.addEventListener('click', () => {
      const el = document.getElementById(b.dataset.toggle); const open = el.hidden; el.hidden = !open; b.setAttribute('aria-expanded', open);
    }));
  }
  function sameForecastSize(saved, actual) {
    return Number(actual) > 0 && (saved === 'any' || (saved != null && Number(saved) > 0 && Number(saved) === Number(actual)));
  }
  function modelLine(m, actualSize) {
    const sz = m.size_used && m.size_used !== 'any' && String(m.size_used) !== String(actualSize) ? `for ${n0(+m.size_used)} invited, ` : '';
    return `<div class="mline"><span class="mname">${esc(m.family === 'Other saved model' ? m.label : m.family)}</span>
      <span class="mval num">${n1(m.forecast)}</span><span class="mmiss num">${m.error > 0 ? '+' : ''}${n1(m.error)}</span>
      <span class="hint">${sz}saved ${esc(fmtDate(String(m.made_at).slice(0, 10)))}${m.low != null ? `, range ${n0(m.low)}–${n0(m.high)} ${m.in_range ? '<span class="ok">hit</span>' : '<span class="bad">missed</span>'}` : ''}</span></div>`;
  }
  function sideBySide(list, opts) {
    opts = opts || {};
    if (!list.length) return '';
    let hasSim = false;
    const howTxt = h => h === 'exact' ? '' : h === 'extended' ? ' (extended to this size)' : h === 'interpolated' ? ' (between its saved sizes)' : ' (average of two models)';
    const rows = list.map((x, i) => {
      const best = (x.matched || []).filter(m => m.conditional_scenario === false);
      const all = x.models || [];
      if (best.some(m => m.family === 'Pool simulation')) hasSim = true;
      const id = (opts.id || 'sb') + i;
      const experimental = (opts.challenger || []).find(r => String(r.round) === String(x.n) && r.date === x.date &&
        r.type === x.type && r.size === x.size && r.actual === x.cutoff);
      const experimentalLine = experimental ? experimental.status === 'scored'
        ? `<p class="small"><b>Experimental challenger:</b> ${n1(experimental.challenger)}, miss ${experimental.challenger_error > 0 ? '+' : ''}${n1(experimental.challenger_error)}${experimental.challenger_low != null ? `, estimated range ${n1(experimental.challenger_low)}–${n1(experimental.challenger_high)}` : ''}. Saved before the draw date${experimental.size_basis === 'interpolated' ? '; estimated between saved sizes' : experimental.size_basis === 'size_independent' ? '; size-independent forecast' : ''}.</p>`
        : `<p class="small muted">Experimental challenger not scored: ${esc(experimental.reason)}.</p>` : '';
      const lines = best.length ? best.map(m => `<div class="mline"><span class="mname">${esc(m.family === 'Main model (headline at the time)' ? 'Main model' : m.family)}</span>
          <span class="mval num">${n1(m.value)}</span><span class="mmarg num">${m.margin != null ? '±' + n1(m.margin) : ''}</span><span class="mmiss num ${m.in_margin === false ? 'bad' : m.in_margin ? 'ok' : ''}">${m.error > 0 ? '+' : ''}${n1(m.error)}</span>
          <span class="hint">at ${n0(x.size)} invited${esc(howTxt(m.how))}; ${m.family === 'Two-model average' ? 'inputs saved by' : 'saved'} ${esc(fmtDate(String(m.made_at).slice(0, 10)))}${m.family === 'Two-model average' ? '; average may be calculated after the round' : ''}${m.baseline ? '; a no-change baseline: the model warned before the round that it could not see the Nov 3 rule change' : ''}${m.margin != null ? `; margin from ${esc(m.margin_basis)}` : ''}</span></div>`).join('')
        : (x.ours && x.ours.conditional_scenario === false ? `<div class="mline"><span class="mname">Main model</span><span class="mval num">${n1(x.ours.forecast)}</span><span class="mmarg num">${x.ours.low != null ? '±' + n1((x.ours.high - x.ours.low) / 2) : ''}</span><span class="mmiss num">${sameForecastSize(x.ours.size_used, x.size) ? `${x.ours.error > 0 ? '+' : ''}${n1(x.ours.error)}` : 'Not comparable'}</span><span class="hint">saved ${esc(fmtDate(String(x.ours.made_at).slice(0, 10)))}${x.ours.size_used && !sameForecastSize(x.ours.size_used, x.size) ? `; forecast for ${n0(+x.ours.size_used)} invited` : ''}</span></div>` : '');
      return `<div class="vsrow"><div><b>#${x.n} ${esc(typeName(x.type))}</b><div class="hint">${esc(fmtDate(x.date, 'day'))}${opts.year ? ', ' + D(x.date).getUTCFullYear() : ''}, ${n0(x.size)} invited</div></div>
        <div class="vsact"><span class="muted small">IRCC actual</span><div class="act-num num">${x.cutoff}</div></div>
        <div>${lines ? `<div class="mhead"><span>Models from pre-round forecasts</span><span>Cutoff</span><span>Margin</span><span>Miss</span></div>${lines}` : '<span class="muted small">No comparable forecast available for this round.</span>'}
          ${experimentalLine}<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px">${all.length ? `<button class="btn quiet small-btn" data-toggle="${id}" aria-expanded="false" aria-controls="${id}">All ${all.length} saved forecasts</button>` : ''}<a class="btn quiet small-btn" href="forecasts.html?type=${esc(x.type)}">All ${esc(typeName(x.type))} projections</a></div>
          ${all.length ? `<div id="${id}" hidden class="small" style="margin-top:6px"><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Model</th><th>Saved</th><th class="r">For size</th><th class="r">Cutoff</th><th class="r">Saved margin</th><th class="r">Miss</th></tr></thead><tbody>${all.map(m => `<tr><td>${esc(m.family === 'Other saved model' ? m.label : m.family)}${m.conditional_scenario === true ? ' (scenario selected using later events)' : m.conditional_scenario == null ? ' (scenario status unknown)' : ''}</td><td>${esc(String(m.made_at).replace('T', ' '))}</td><td class="r num">${m.size_used === 'any' ? 'any' : n0(+m.size_used)}</td><td class="r num">${n1(m.forecast)}</td><td class="r num">${m.margin != null ? '±' + n1(m.margin) : 'not saved'}</td><td class="r num">${m.conditional_scenario === false && sameForecastSize(m.size_used, x.size) ? `${m.error > 0 ? '+' : ''}${n1(m.error)}` : 'Not comparable'}</td></tr>`).join('')}</tbody></table></div><p class="hint">Each source's latest forecast saved before the round is shown at its saved size. A different size or scenario selected using later events is not a comparable miss.</p></div>` : ''}</div></div>`;
    }).join('');
    return `<div class="vs-list">${rows}</div><p class="small muted">Cutoffs use IRCC's actual round size. Values may be estimated between or extended beyond saved sizes; averages may be reconstructed after the round. These estimates are not proof of prospective accuracy. Margins can use these reconstructed errors, historical tests, or assumptions; future coverage is not guaranteed. Miss = estimate minus IRCC's cutoff.</p>${hasSim ? simNote(true) : ''}`;
  }
  P.sideBySide = sideBySide;

  // ---------- tickets: the same layout for every projection; green with misses once IRCC publishes ----------
  const SHORT = {'Two-model average': 'Average', 'Pool simulation': 'Simulation', 'Equation model': 'Equation', 'Statistical model': 'Statistical',
    'Size-moved last cutoff': 'Last cutoff, size-moved', 'Mean of last 3': 'Mean of last 3', 'Main model (headline at the time)': 'Main model',
    'Headline (two models combined)': 'Average', 'Headline': 'Headline'};
  function forecastTicket(e, context) {
    const f = e.forecast || {}; const rows = f.rows || [];
    const top = mostLikelyRow(rows, f.typical_size);
    const ms = rankedForecastModels(f, e.type, context);
    return `<div class="ticket forecast"><div class="t-type">${esc(typeName(e.type))}?</div>
      <div class="t-cut num">${top ? n0(top.cutoff) : '—'}</div>
      <div class="t-sub num">${pct(e.p_now)} chance${top ? `, likely ${top.low}–${top.high}` : ''}${f.models_size ? `<br>at ${n0(f.models_size)} invited` : ''}${top && f.values_for ? `<br>cutoff computed for ${esc(fmtDate(f.values_for))}` : ''}</div>
      ${ms.map(m => `<div class="t-vs num">${esc(SHORT[m.family] || m.family)} ${m.value == null ? 'unavailable' : n1(m.value)}; margin ${esc(modelMargin(m))}${modelConfidence(m) ? `<br>${esc(modelConfidence(m))}` : ''}${m.note ? `<br>${esc(m.note)}` : ''}</div>`).join('')}</div>`;
  }
  function confirmedTicket(x) {
    return `<div class="ticket confirmed"><div class="t-type">${esc(typeName(x.type))}</div><div class="t-cut num">${x.cutoff}</div><div class="t-sub num">#${x.n}, ${n0(x.size)} invited</div>
      ${(x.matched || []).filter(m => m.conditional_scenario === false).map(m => `<div class="t-vs num">${esc(SHORT[m.family] || m.family)}${m.baseline ? ' (no-change baseline)' : ''} ${n1(m.value)}${m.margin != null ? ` ±${n1(m.margin)}` : ''}, miss ${m.error > 0 ? '+' : ''}${n1(m.error)}${m.in_margin === true ? ' ✓' : m.in_margin === false ? ' ✗' : ''}</div>`).join('')}</div>`;
  }
  // one Monday-to-Friday strip; forecasts go on their likely day when the calendar gives one, the rest are listed under it
  function weekStrip(wk, today, opts) {
    opts = opts || {};
    const days = [0, 1, 2, 3, 4].map(i => addDays(wk.monday, i));
    const hcE = wk.expected.find(e => e.type === 'Healthcare');
    const hcDate = hcE && hcE.forecast && hcE.forecast.date;
    const dayOf = e => {
      const d = e.forecast && e.forecast.date;
      if (e.type === 'Healthcare' && hcDate && days.includes(hcDate) && hcDate >= today) return hcDate;
      if (e.type === 'Physicians' && hcDate && days.includes(addDays(hcDate, -1)) && addDays(hcDate, -1) > today) return addDays(hcDate, -1);
      if (['CEC', 'PNP', 'French'].includes(e.type) && d && days.includes(d) && d > today) return d;
      return null;
    };
    const minP = opts.minP || 0.05;
    const strip = days.map(d => {
      const conf = (wk.happened || []).filter(x => x.date === d).map(confirmedTicket).join('');
      const fc_ = wk.expected.filter(e => dayOf(e) === d && e.p_now >= minP).map(e => forecastTicket(e, opts.context)).join('');
      const cls = d === today ? 'today' : d < today ? 'past' : '';
      return `<div class="day ${cls}"><div class="day-name"><b>${DAYS[D(d).getUTCDay()]}</b><span>${fmtDate(d)}</span></div>${conf}${fc_}${!conf && !fc_ ? `<div class="small muted" style="margin-top:8px">${d < today ? 'No round' : ''}</div>` : ''}</div>`;
    }).join('');
    const anyDay = wk.expected.filter(e => !dayOf(e) && e.p_now >= (opts.anyMin || 0.1));
    return `<div class="days">${strip}</div>
      ${anyDay.length ? `<p class="small" style="margin:14px 0 6px"><b>Also possible on any ${wk.in_progress ? 'remaining ' : ''}day:</b></p><div class="any-day">${anyDay.map(e => forecastTicket(e, opts.context)).join('')}</div>` : ''}`;
  }

  // ---------- HOME HERO: the answer people come for (will I be invited, when, at what cutoff) ----------
  function nextDrawCandidates(w, today) {
    const wks = [w.this_week, w.next_week].filter(Boolean);
    const out = [];
    wks.forEach(wk => (wk.expected || []).forEach(e => {
      const f = e.forecast || {}; const top = mostLikelyRow(f.rows || [], f.typical_size);
      if (!top || !f.date || f.date < today || e.p_now < 0.1) return;
      const wd = new Date(f.date + 'T12:00:00Z').getUTCDay(); if (wd === 0 || wd === 6) return;
      out.push({e, f, top, date: f.date});
    }));
    return out.sort((a, b) => a.date.localeCompare(b.date) || b.e.p_now - a.e.p_now);
  }
  function countdown(date, today) {
    const d = Math.round((D(date) - D(today)) / 86400000);
    return d <= 0 ? 'today' : d === 1 ? 'tomorrow' : `in ${d} days`;
  }
  function chanceIfRuns(e, y) {
    const rows = (e.forecast && e.forecast.rows) || []; if (y == null || !rows.length) return null;
    return rows.some(r => r.p_size != null) ? pInvitedRound(y, rows) : pInvited(y, mostLikelyRow(rows, e.forecast.typical_size));
  }
  // plain-language read of the situation: what it means, what to do next
  function verdictHtml(y, cands) {
    const profiled = cands.some(c => eligibleFor(c.e.type) !== null);
    const steps = `<div class="next-steps"><span class="hero-label">What you can do now</span>
        <a href="calculator.html">See what would raise my score</a><a href="forecasts.html">Look at categories I may qualify for</a><a href="explore.html">See how cutoffs have moved</a></div>`;
    if (!profiled) {
      const top = cands.slice().sort((a, b) => (chanceIfRuns(b.e, y) || 0) - (chanceIfRuns(a.e, y) || 0))[0];
      return `<div class="verdict calm" role="status"><b>Here is how ${y} compares.</b><p>${top ? `By score alone, the best match coming up is the ${esc(typeName(top.e.type))} draw on ${esc(fmtDate(top.date, 'day'))} (cutoff near ${n0(top.top.cutoff)}${top.f.values_for ? `, computed for ${esc(fmtDate(top.f.values_for))}` : ''}). ` : ''}Whether you can be invited also depends on your category, so check which draws fit your profile first. It takes about two minutes.</p>${steps}</div>`;
    }
    const opts = cands.map(c => ({c, p: eligibleFor(c.e.type) === false ? null : chanceIfRuns(c.e, y)})).filter(o => o.p != null);
    if (!opts.length) return `<div class="verdict calm" data-calc="1"><b>Not sure which draws fit you yet.</b><p>Set up your profile to see eligible draws and ways to improve your CRS score.</p><a class="btn primary" href="calculator.html">Check my eligibility</a></div>`;
    const best = opts.slice().sort((a, b) => b.p - a.p || a.c.date.localeCompare(b.c.date))[0]; const gap = Math.round(best.c.top.cutoff - y);
    const when = `${typeName(best.c.e.type)} draw on ${fmtDate(best.c.date, 'day')}${best.c.f.values_for ? ` (cutoff computed for ${fmtDate(best.c.f.values_for)})` : ''}`;
    let tone, head, body;
    if (best.p >= 0.8) { tone = 'good'; head = 'Good news: you are in a strong spot.'; body = `If the ${esc(when)} runs, your ${y} is above the cutoff we expect (about ${n0(best.c.top.cutoff)}). We can't promise a draw happens, so keep your profile current.`; }
    else if (best.p >= 0.3) { tone = 'close'; head = 'It is close, and that is okay.'; body = `For ${esc(when)}, we expect a cutoff near ${n0(best.c.top.cutoff)}. You are ${gap > 0 ? gap + ' points under' : 'near'} it. Cutoffs move a few points from draw to draw, so it could go either way.`; }
    else { tone = 'wait'; head = 'Probably not this week, and that is normal.'; body = `The closest fit is ${esc(when)}, with a cutoff near ${n0(best.c.top.cutoff)}${gap > 0 ? ` (${gap} points above you)` : ''}. Most people wait through several draws. Cutoffs rise and fall, and different categories open different doors.`; }
    return `<div class="verdict ${tone}" role="status"><b>${head}</b><p>${body}</p>
      <p class="small muted">This is our estimate, not an IRCC decision. We update it after every draw.</p>
      ${steps}</div>`;
  }
  const guideHtml = `<details class="guide"><summary>New to Express Entry? Plain-English guide</summary>
    <dl><dt>CRS score</dt><dd>The points IRCC gives your profile. Higher is better.</dd>
    <dt>Cutoff</dt><dd>The lowest score invited in a draw. If yours is at or above it, you get an invitation (ITA).</dd>
    <dt>Round or draw</dt><dd>One batch of invitations. IRCC runs several types, such as all programs, CEC, French, or healthcare.</dd>
    <dt>"Chance"</dt><dd>How likely a draw is to run and to invite your score, based on past draws. It is a guide, not a promise.</dd></dl></details>`;

  function heroHtml(w, today, recent, rounds) {
    const y = you(); const cands = nextDrawCandidates(w, today); const nx = cands[0];
    const nextCard = nx ? `<div class="hero-next"><span class="hero-label">Next likely draw · forecast</span>
        <strong>${esc(typeName(nx.e.type))}</strong><span class="hero-when">${esc(fmtDate(nx.date, 'day'))} · ${esc(countdown(nx.date, today))}</span>
        <div class="home-stats"><div><b class="num">${n0(nx.top.cutoff)}</b><small>likely cutoff (${nx.top.low}–${nx.top.high})${nx.f.values_for ? `, computed for ${esc(fmtDate(nx.f.values_for))}` : ''}</small></div><div><b class="num">${pct(nx.e.p_now)}</b><small>chance it runs</small></div></div>
        <span class="small">Most likely size ${n0(nx.top.size)}. <a href="forecasts.html?type=${esc(nx.e.type)}">Explore every size</a></span>
        ${y != null ? `<span class="hero-you">Your ${y}: <b>${pct(chanceIfRuns(nx.e, y))}</b> chance if it runs</span>` : ''}</div>`
      : `<div class="hero-next"><span class="hero-label">Next likely draw · forecast</span><strong>No draw forecast yet</strong><span class="small">Check back after IRCC's next announcement.</span></div>`;
    const chances = y != null ? cands.slice(0, 5).map(c => { const p = chanceIfRuns(c.e, y); const el = eligibleFor(c.e.type);
      return `<li><span>${esc(typeName(c.e.type))} <small class="muted">${esc(fmtDate(c.date, 'day'))}${c.f.values_for ? `, cutoff computed for ${esc(fmtDate(c.f.values_for))}` : ''}</small></span><span class="num">${el === false ? '<span class="muted">not eligible</span>' : pct(p)}</span></li>`; }).join('') : '';
    const latest = (rounds || []).slice().sort((x, y) => y.date.localeCompare(x.date) || y.n - x.n)[0];
    const last = recent[0] && (!latest || recent[0].n >= latest.n) ? recent[0] : latest;
    let lastCard;
    if (last) {
      const lead = (last.matched || []).find(m => m.conditional_scenario === false), o = last.ours && last.ours.conditional_scenario === false ? last.ours : null;
      const fv = lead ? lead.value : (o ? o.forecast : null);
      const lo = lead && lead.margin != null ? lead.value - lead.margin : (o && o.low != null ? o.low : null);
      const hi = lead && lead.margin != null ? lead.value + lead.margin : (o && o.high != null ? o.high : null);
      const miss = fv != null ? last.cutoff - fv : null, inr = lo != null && last.cutoff >= lo && last.cutoff <= hi;
      const dow = new Date(last.date + 'T12:00:00Z').getUTCDay(), mon = addDays(last.date, -((dow + 6) % 7));
      const same = (w.this_week.happened || []).filter(r => r.n !== last.n && r.date >= mon && r.date <= addDays(mon, 6));
      lastCard = `<div class="hero-next hero-last"><span class="hero-label">Last draw</span>
        <strong>${esc(typeName(last.type))}</strong><span class="hero-when">${esc(fmtDate(last.date, 'day'))} · ${n0(last.size)} invited</span>
        <div class="home-stats"><div><b class="num">${n0(last.cutoff)}</b><small>IRCC cutoff</small></div>${fv != null ? `<div><b class="num">${n1(fv)}</b><small>our forecast${lo != null ? ` (${n0(lo)}–${n0(hi)})` : ''}</small></div>` : ''}</div>
        ${miss != null ? `<span class="hero-miss ${inr || Math.abs(miss) <= 5 ? 'good' : 'bad'}">${inr ? 'Inside our range' : 'Outside our range'} · ${miss > 0 ? '+' : ''}${n1(miss)} vs forecast</span>` : '<span class="small">No forecast was saved for this round.</span>'}
        ${same.length ? `<span class="small">Also that week: ${same.map(r => `${esc(typeName(r.type))} ${n0(r.cutoff)}`).join(', ')}</span>` : ''}
        <span class="small"><a href="lookback.html?week=${esc(mon)}">See that week's draws</a> · <a href="lookback.html">All past draws</a></span></div>`;
    } else lastCard = '<div class="hero-next hero-last"><span class="hero-label">Last draw</span><strong>No rounds yet</strong></div>';
    const ticker = (rounds || []).slice().sort((a, b) => b.date.localeCompare(a.date) || b.n - a.n).slice(0, 6)
      .map(r => `<a class="chip" href="explore.html"><b>${esc(typeName(r.type))}</b> <span class="num">${n0(r.cutoff)}</span> <small>${esc(fmtDate(r.date))}</small></a>`).join('');
    const verdict = y != null ? verdictHtml(y, cands) : '';
    const calcHero = chances && !verdict.includes('data-calc') ? `<div class="hero-chances"><span class="hero-label dark">CRS calculator</span><p class="small muted">Your saved score is <b>${y}</b>.</p><ul class="g-list"><li><span>Score your profile with IRCC's current points grid</span></li><li><span>See what would raise it most</span></li><li><span>Check which draws you can be invited in</span></li></ul><a class="btn primary" href="calculator.html">Update my score</a></div>` : '';
    const mine = y != null ? `<div class="hero-main"><p class="eyebrow">Your result</p>
        ${verdict}
        ${calcHero}
      </div>` : '';
    return `<section class="hero${y != null ? '' : ' solo'}" aria-label="Latest draws">
      ${mine}
      <div class="hero-side">${nextCard}${lastCard}</div>
    </section>
    <div class="ticker" aria-label="Recent IRCC rounds"><span class="hero-label dark">Latest rounds</span>${ticker}</div>
    `;
  }

  // ---------- WHAT THE DATA SAYS: stats, chart and table for one category, with the visitor's score marked ----------
  function median(a) { const b = a.slice().sort((x, y) => x - y), m = b.length >> 1; return b.length ? (b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2) : null; }
  function dataPanel(rounds, type, y, today) {
    const from = addDays(today, -365).toString().slice(0, 10);
    const rs = rounds.filter(r => r.type === type && r.cutoff != null && r.date >= from).sort((a, b) => a.date.localeCompare(b.date));
    if (!rs.length) return '<p class="muted">No draws of this type in the last 12 months.</p>';
    const cuts = rs.map(r => r.cutoff), med = median(cuts), sizes = rs.map(r => r.size).filter(Boolean);
    const above = y != null ? rs.filter(r => y >= r.cutoff).length : null;
    const stat = (v, l) => `<div class="stat"><b class="num">${v}</b><small>${l}</small></div>`;
    const rows = rs.slice(-8).reverse().map(r => `<tr><td>${esc(fmtDate(r.date, 'y'))}</td><td class="num">${n0(r.size)}</td><td class="num">${n0(r.cutoff)}</td>${y != null ? `<td class="num ${y >= r.cutoff ? 'ok' : 'bad'}">${y >= r.cutoff ? '+' : '−'}${Math.abs(y - r.cutoff)}</td>` : ''}</tr>`).join('');
    return `<div class="stats">${stat(rs.length, 'draws in 12 months')}${stat(n0(med), 'median cutoff')}${stat(`${n0(Math.min(...cuts))}–${n0(Math.max(...cuts))}`, 'cutoff range')}${stat(n0(median(sizes)), 'typical invitations')}${above != null ? stat(`${above} of ${rs.length}`, `draws your ${y} would have cleared`) : ''}</div>
      ${lineChart([{name: typeName(type) + ' cutoff', color: 'var(--ink)', points: rs.map(r => ({x: r.date, y: r.cutoff}))}], {h: 220, label: 'Cutoff of each ' + typeName(type) + ' draw over the last 12 months', hline: y != null ? y : undefined, yExtra: y != null ? [y] : [], hlineLabel: y != null ? 'Your ' + y : undefined})}
      <div class="table-wrap" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table class="data"><caption class="sr-only">Latest ${esc(typeName(type))} draws</caption><thead><tr><th>Date</th><th>Invited</th><th>Cutoff</th>${y != null ? '<th>You vs cutoff</th>' : ''}</tr></thead><tbody>${rows}</tbody></table></div>`;
  }
  function dataSection(rounds, y, today, startType) {
    const from = addDays(today, -365).toString().slice(0, 10), cnt = {};
    rounds.forEach(r => { if (r.date >= from && r.cutoff != null) cnt[r.type] = (cnt[r.type] || 0) + 1; });
    const types = Object.keys(cnt).filter(t => cnt[t] >= 2).sort((a, b) => cnt[b] - cnt[a]);
    const cur = types.includes(startType) ? startType : types[0];
    return `<section class="data-section" aria-labelledby="data-h"><h2 id="data-h">What the data says</h2>
      <p class="muted">${n0(rounds.length)} real IRCC draws analysed since 2015. Pick a category to see how its cutoffs have behaved${y != null ? ` against your ${y}` : ''}.</p>
      <div class="chips" role="tablist" aria-label="Category">${types.map(t => `<button type="button" role="tab" class="pill" data-t="${esc(t)}" aria-selected="${t === cur}">${esc(typeName(t))} <small>${cnt[t]}</small></button>`).join('')}</div>
      <div id="data-panel" role="tabpanel">${cur ? dataPanel(rounds, cur, y, today) : ''}</div>
      <p class="explore-more">Want more? <a href="explore.html">Filter every draw since 2015</a> · <a href="forecasts.html">See forecasts by size</a> · <a href="record.html">Check how accurate we have been</a></p></section>`;
  }

  // ---------- AT A GLANCE: the three things people open the site for, visible on first load ----------
  function glanceHtml(w, today, rounds, recent, context) {
    const y = you(), cands = nextDrawCandidates(w, today);
    const fcTypes = (context && context.forecasts && context.forecasts.types) || {};
    const catOrder = ['PNP', 'CEC', 'French', 'Healthcare', 'Physicians', 'SeniorManagers', 'STEM', 'Trades', 'Education', 'Transport', 'Military'];
    const catTypes = [...new Set(cands.map(c => c.e.type).concat(catOrder))].filter(t => fcTypes[t] && fcTypes[t].next && (fcTypes[t].next.rows || []).length);
    const fc = cands.slice(0, 4).map(c => {
      const ms = rankedForecastModels(c.e.forecast, c.e.type, context).slice(0, 3);
      const lines = ms.length ? `<div class="g-models"><div class="gm-head gm4"><span>Model</span><span>Cutoff</span><span>Margin</span><span>Range</span></div>${ms.map(m => `<div class="gm-line gm4"><span>${esc(m.family)}</span><span class="num">${m.value == null ? '—' : n1(m.value)}</span><span class="num">${m.margin != null ? '±' + n1(m.margin) : '—'}</span><span class="num">${m.margin != null && m.value != null ? n0(m.value - m.margin) + '–' + n0(m.value + m.margin) : (m.low != null ? n0(m.low) + '–' + n0(m.high) : '—')}</span></div>`).join('')}</div>` : '';
      return `<li class="g-item"><a class="g-res" href="forecasts.html?type=${esc(c.e.type)}" aria-label="${esc(typeName(c.e.type))} forecasts"><span class="g-top"><span class="g-name"><i class="dot"></i>${esc(typeName(c.e.type))}</span><span class="badge near">${pct(c.e.p_now)} chance</span></span>
        <span class="g-meta muted">${esc(fmtDate(c.date, 'day'))} · most likely size ${n0(c.top.size)}</span>
        <span class="g-nums"><span><small>Likely cutoff</small><b class="num">${n0(c.top.cutoff)}</b></span><span><small>Range</small><b class="num">${c.top.low}–${c.top.high}</b></span>${y != null ? `<span><small>Your ${y}</small><b class="num">${eligibleFor(c.e.type) === false ? 'n/a' : pct(chanceIfRuns(c.e, y))}</b></span>` : ''}</span>${lines}<span class="g-go">Open ${esc(typeName(c.e.type))} →</span></a></li>`;
    }).join('');
    const calcPart = `<section class="g-part g-part-calc" aria-labelledby="g-calc-h"><h2 id="g-calc-h">CRS calculator</h2><p class="small muted">${y != null ? `Your saved score is <b>${y}</b>.` : 'Find your score in a few minutes.'}</p><ul class="g-list"><li><span>Score your profile with IRCC's current points grid</span></li><li><span>See what would raise it most</span></li><li><span>Check which draws you can be invited in</span></li></ul><a class="btn primary" href="calculator.html">${y != null ? 'Update my score' : 'Calculate my score'}</a></section>`;
    const chancesPart = `<section class="g-part g-part-calc hero-chances" aria-labelledby="g-ch-h"><h2 id="g-ch-h">Your chance if each round runs</h2><ul>${cands.slice(0, 5).map(c => `<li><span>${esc(typeName(c.e.type))} <small class="muted">${esc(fmtDate(c.date, 'day'))}</small></span><span class="num">${eligibleFor(c.e.type) === false ? '<span class="muted">not eligible</span>' : pct(chanceIfRuns(c.e, y))}</span></li>`).join('')}</ul><a class="small" href="#draw-week">See every category →</a></section>`;
    return `<section class="glance" aria-label="At a glance">
      <article class="g-card" id="forecast-overview"><h2>Forecasts</h2><p class="small muted">Next likely draws: cutoff, range and the models behind it</p><ul class="g-list g-results">${fc || '<li>No draw forecast yet.</li>'}</ul><a class="g-link" href="forecasts.html">All categories and sizes →</a></article>
      <article class="g-card g-calc">
        <section class="g-part" aria-labelledby="g-score-h"><h2 id="g-score-h">Will your score get an invitation?</h2>
          <form class="hero-score" id="hero-score"><span class="g-step" id="g-cat-l">1. Pick a category</span>
            <div class="g-cats" role="group" aria-labelledby="g-cat-l">${catTypes.map((t, i) => `<button type="button" class="pill" data-t="${esc(t)}" aria-pressed="${i === 0}">${esc(typeName(t).replace(/ \(.*\)/, ""))}</button>`).join('')}</div>
            <label for="hero-crs" class="g-step">2. Your CRS score</label>
            <div class="hero-row"><input id="hero-crs" type="number" inputmode="numeric" min="0" max="1200" placeholder="e.g. 470" ${y != null ? `value="${y}"` : ''}><button class="btn primary" type="submit">Calculate</button></div>
            <span class="small muted">Saved only on this device. You will get your answer and that category's full forecast.</span></form></section>
        ${y != null && cands.length ? chancesPart : calcPart}
      </article>
    </section>
    <p class="small muted">Forecasts are estimates, not facts or IRCC announcements, and not immigration advice. Data as of ${esc(String(w.made_at).replace('T', ' '))} Toronto time.</p>`;
  }

  // ---------- HOME ----------
  P.home = async function () {
    const [w, fc, challengerRecord, challenger, sc, rounds] = await Promise.all([
      data('week'), data('forecasts'), data('challenger_record').catch(() => null),
      data('challenger').catch(() => null), data('scorecard').catch(() => null), data('rounds')
    ]);
    const challengerRounds = challengerRecord && Array.isArray(challengerRecord.rounds) ? challengerRecord.rounds : [];
    const modelContext = {forecasts: fc, challenger, challengerRecord, scorecard: sc};
    const dateParts = new Intl.DateTimeFormat('en-CA', {timeZone: 'America/Toronto', year: 'numeric', month: '2-digit', day: '2-digit'})
      .formatToParts(new Date()).reduce((out, part) => { out[part.type] = part.value; return out; }, {});
    const today = `${dateParts.year}-${dateParts.month}-${dateParts.day}`;
    const wk = w.this_week, ended = today > wk.friday, y = you();
    const next = w.next_week && w.next_week.friday >= today ? w.next_week : null;
    const recent = sc ? sc.live.filter(r => r.date >= '2026-10-28').map(r => ({n: r.round, date: r.date, type: r.type, size: r.size, cutoff: r.actual,
      models: (sc.models_by_round || {})[String(r.round)] || [], matched: (sc.matched_by_round || {})[String(r.round)] || [],
      ours: r.forecast != null ? {forecast: r.forecast, low: r.low, high: r.high, size_used: r.size_used, error: r.error, in_range: r.in_range === true || r.in_range === 'True', made_at: r.made_at} : null})).reverse() : [];
    const rest = wk.expected.filter(e => e.p_now >= 0.05);
    const unlikely = wk.expected.filter(e => e.p_now > 0 && e.p_now < 0.05);
    const nextMain = next ? next.expected.filter(e => e.p_now >= 0.10) : [];
    const nextLow = next ? next.expected.filter(e => e.p_now > 0 && e.p_now < 0.10) : [];
    // the week's locked forecast and when it was locked: after IRCC's pool snapshot, else at the start of the week; later changes are labelled
    const lockNote = wk => (wk && wk.lock) ? `<p class="small muted lock-note">🔒 <strong>Locked forecast</strong>, ${esc(fmtDate(wk.lock.locked_at.slice(0, 10), 'day'))} ${esc(wk.lock.locked_at.slice(11, 16))} Toronto time${wk.lock.basis === 'pool_snapshot' && wk.lock.snapshot_as_of ? `, after IRCC's pool snapshot of ${esc(fmtDate(wk.lock.snapshot_as_of, 'day'))}` : ', at the start of the week'}. This is the forecast we're scored on.${(wk.expected || []).some(e => e.updated_after_lock) ? ` Updated since the lock: ${wk.expected.filter(e => e.updated_after_lock).map(e => esc(typeName(e.type))).join(', ')}. The locked version is kept on record.` : ''}</p>` : '';
    const closedNote = wk => (wk && wk.closed_days && wk.closed_days.length) ? `<p class="holiday-note">🗓 <strong>Holiday schedule:</strong> ${wk.closed_days.map(d => esc(d.day + ' ' + fmtDate(d.date, 'day') + ' (' + d.reason + ')')).join(', ')}. IRCC does not draw on these days, so rounds are pushed earlier in the week or skipped, and chances are lower.</p>` : '';
    const nextBlock = next ? `<span id="next-week"></span><h2>${today >= next.monday ? 'Expected draw week' : 'Next expected draw week'}: ${esc(fmtRange(next.monday, next.friday))}</h2>${lockNote(next)}${closedNote(next)}
      <p class="muted">Early call${next.call_made_at ? `, saved ${esc(fmtDate(String(next.call_made_at).slice(0, 10), 'y'))}` : ''}. These are estimates, not an IRCC schedule; draws can happen in other weeks.${w.today !== today ? ' The view has not yet been updated today.' : ''}</p>
      <section class="week" aria-label="Next expected draw week, day by day">${weekStrip(Object.assign({happened: [], in_progress: false}, next), today, {minP: 0.10, anyMin: 0.10, context: modelContext})}
        <div class="legend"><span><span class="key f"></span>Forecast, with each model's projection and margin</span></div></section>
      <h3>Details for the expected week</h3>
      <div class="rows" id="next">${nextMain.map((e, i) => forecastRow(e, null, fc.healthcare, 'n' + i, 'in this expected week', modelContext)).join('')}</div>
      ${nextLow.length ? `<p class="small muted" style="margin-top:10px">Less likely that week (under 10% each): ${nextLow.map(e => `${esc(typeName(e.type))} ${pct(e.p_now)}`).join(', ')}.</p>` : ''}`
      : '<h2>Next expected draw week</h2><p class="muted">An upcoming week forecast is not currently available.</p>';
    const main = $('#main');
    const intro = `
        <div class="home-heading">
          <p class="eyebrow">Independent Express Entry insights</p>
          <h1>Express Entry draws, forecasts and your CRS score</h1>
          <p class="lede">Follow confirmed IRCC results, explore estimated cutoffs and see where your score stands.</p>
        </div>
        ${heroHtml(w, today, recent, rounds)}`;
    const live = `
        <nav class="jump" aria-label="Jump to"><a href="#forecast-overview">Forecasts</a><a href="#hero-score">Check your score</a><a href="#draw-week">Draw week</a>${wk.happened.length ? '<a href="#last-results">Last draw results</a>' : ''}${next ? '<a href="#next-week">Next week</a>' : ''}<a href="#data-h">Explore the data</a></nav>
        ${glanceHtml(w, today, rounds, recent, modelContext)}
        <div id="draw-week"></div>
        ${ended ? nextBlock : ''}
        ${!ended ? `<h2>Express Entry rounds this week</h2>
        ${lockNote(wk)}<p class="lede">${esc(fmtRange(wk.monday, wk.friday))}. Rounds IRCC has confirmed are solid. Everything with a dotted edge is our forecast, with its chance and its likely range.</p>
        <details class="panel read-guide"><summary>How to read this week's forecasts</summary>
          <ul class="small"><li>Solid green cards are rounds IRCC has confirmed; dotted gold cards are DrawSight forecasts, not announcements.</li>
            <li><b>Chance this week</b> estimates whether a round of that type will happen. <b>Your chance if it runs</b> estimates whether your score reaches its cutoff. They answer different questions.</li>
            <li>The <b>range</b> uses historical misses or model assumptions. Future coverage is unverified, especially for rare categories. Chances are estimates, not guarantees.</li></ul>
        </details>
        <div class="you-bar">${y ? `<div><span class="muted small">Your CRS score</span><div class="you-score num">${y}</div></div><div class="you-cats"><span class="muted small">You look eligible for</span><div>${(youCats() || []).length ? [...new Set(youCats())].map(c => `<span class="pill">${esc(typeName(c))}</span>`).join(' ') : '<span class="small">Add your occupation in the calculator to see your categories.</span>'}</div></div><a class="btn" href="calculator.html">Update</a>`
          : `<div><b>Where do you stand?</b><div class="small muted">Work out your CRS score with the Nov 2026 rules and see which programs and categories you qualify for. Every forecast on this page then shows your chance.</div></div><a class="btn primary" href="calculator.html">Calculate my score and eligibility</a>`}</div>
        <section class="week" aria-label="This week, day by day">
          <div class="week-head"><h2>${wk.in_progress ? (wk.grid_week === false ? 'This week' : 'This draw week') : 'Next draw week'}</h2><span class="small muted">Chances saved before the week: ${esc(wk.call_made_at ? fmtDate(wk.call_made_at.slice(0, 10), 'y') : 'none')}${wk.in_progress ? ', adjusted for days passed' : ''}. View updated ${esc(String(w.made_at).replace('T', ' '))} Toronto time; within-day timing is approximate.</span></div>
          ${weekStrip(wk, today, {context: modelContext})}
          <div class="legend"><span><span class="key c"></span>Confirmed by IRCC</span><span><span class="key f"></span>Forecast</span>${y ? '<span><span class="key y"></span>Your score</span>' : ''}</div>
          <p class="small muted" style="margin-top:8px">${esc(w.note)}</p>
        </section>

        <h2 id="forecasts-now">Still possible this week</h2>
        <p class="muted">Chance of at least one round of each type before the week ends, and the cutoff if it runs. Open <b>How we got this</b> for the numbers behind each line.</p>
        <div class="rows" id="exp">${rest.map((e, i) => forecastRow(e, wk, fc.healthcare, i, 'this week', modelContext)).join('') || (wk.between && !wk.call_made_at ? `<p>This is not one of the expected draw weeks, so no chances were saved for it. Since ${esc(fmtDate(wk.between.since, 'y'))}, ${wk.between.with_rounds} of ${wk.between.weeks} such in-between weeks had at least one round.</p>` : '<p>No more rounds expected this week.</p>')}</div>
        ${simNote(true)}
        ${unlikely.length ? `<p class="small muted" style="margin-top:10px">Less likely this week (under 5% each): ${unlikely.map(e => `${esc(typeName(e.type))} ${pct(e.p_now)}`).join(', ')}. <a href="forecasts.html">Their forecasts</a></p>` : ''}` : ''}


        ${wk.happened.length ? `<h2 id="last-results">${ended ? 'Previous forecast week' : 'This week'}: our forecasts against IRCC's results</h2>${sideBySide(wk.happened, {id: 'wk', challenger: challengerRounds})}` : ''}

        ${recent.length ? `<h2>Recent rounds: forecast against actual</h2><p class="muted">Every round since our live record started (Oct 28, 2026), newest first. <a href="record.html">Full track record</a></p>${sideBySide(recent, {year: true, id: 'rc', challenger: challengerRounds})}` : ''}

        ${adSlot('home')}

        ${!ended && next ? nextBlock : ''}

        ${dataSection(rounds, you(), today, (nextDrawCandidates(w, today)[0] || {e: {}}).e.type)}
        <section class="where-next" aria-labelledby="category-guides-h"><h2 id="category-guides-h">Explore draws by category</h2>
          <p class="muted">See recent confirmed results and learn how to read forecasts for each type. Read the <a href="crs-cutoff-guide.html">CRS cutoff guide</a> or the <a href="express-entry-process.html">Express Entry process guide</a>.</p>
          <div class="goal-grid">
            <a href="cec-draws.html"><b>Canadian Experience Class</b><span>CEC draw results and forecasts</span></a>
            <a href="french-draws.html"><b>French-language proficiency</b><span>French-language draw results and forecasts</span></a>
            <a href="pnp-draws.html"><b>Provincial Nominee Program</b><span>PNP draw results and forecasts</span></a>
            <a href="healthcare-draws.html"><b>Healthcare and social services</b><span>Healthcare draw results and forecasts</span></a>
            <a href="stem-draws.html"><b>STEM occupations</b><span>STEM draw results and forecasts</span></a>
            <a href="trade-draws.html"><b>Trade occupations</b><span>Trade draw results and forecasts</span></a>
          </div></section>
        <nav class="journeys goals" aria-labelledby="goals-h"><h2 id="goals-h">What are you looking for?</h2>
          <div class="goal-grid">
            <a href="#draw-week"><i aria-hidden="true">📅</i><b>${ended ? 'What could happen next?' : 'What happened this week?'}</b><span>This week's draws and forecasts</span></a>
            <a href="forecasts.html"><i aria-hidden="true">🎯</i><b>My category</b><span>Forecasts for every draw type and size</span></a>
            <a href="calculator.html"><i aria-hidden="true">🧮</i><b>Raise my score</b><span>Score yourself and see what helps most</span></a>
            <a href="pool.html"><i aria-hidden="true">👥</i><b>Where do I stand?</b><span>Compare with everyone in the pool</span></a>
            <a href="explore.html"><i aria-hidden="true">📈</i><b>See the history</b><span>Every draw since 2015, filterable</span></a>
            <a href="record.html"><i aria-hidden="true">✅</i><b>Can I trust this?</b><span>Our forecasts, scored in public</span></a>
          </div></nav>
        <h2>More</h2>
        <div class="split">
          <div class="panel"><h3 style="margin-top:0">Your score and eligibility</h3><p>Score your profile with IRCC's current points grid, see how it changes on future dates, what would raise it most, and which programs and categories you qualify for.</p><a class="btn primary" href="calculator.html">Open the calculator</a></div>
          <div class="panel"><h3 style="margin-top:0">Look back at any week</h3><p>Pick a past week and compare saved forecasts with IRCC's results. Retrospective backtests are labelled separately.</p><a class="btn" href="lookback.html">Look back</a></div>
        </div>`;
    const prerendered = $('#home-intro', main), liveRoot = $('#home-live', main);
    if (prerendered && liveRoot) {
      if (y != null || prerendered.dataset.madeAt !== w.made_at || prerendered.dataset.today !== today) {
        prerendered.innerHTML = intro;
        prerendered.dataset.madeAt = w.made_at;
        prerendered.dataset.today = today;
      }
      liveRoot.innerHTML = live;
    } else {
      main.innerHTML = `<div class="wrap"><div id="home-intro" data-made-at="${esc(w.made_at)}" data-today="${esc(today)}">${intro}</div><div id="home-live">${live}</div></div>`;
    }
    const sel = $('.data-section .pill[aria-selected="true"]', main);
    if (sel && sel.parentNode && sel.parentNode.scrollTo) sel.parentNode.scrollTo({left: Math.max(0, sel.offsetLeft - 16)});
    $$('.data-section .pill', main).forEach(b => b.addEventListener('click', () => {
      $$('.data-section .pill', main).forEach(x => x.setAttribute('aria-selected', x === b));
      $('#data-panel', main).innerHTML = dataPanel(rounds, b.dataset.t, you(), today);
    }));
    $$('.g-cats .pill', main).forEach(b => b.addEventListener('click', () => {
      $$('.g-cats .pill', main).forEach(x => x.setAttribute('aria-pressed', String(x === b)));
    }));
    const hs = $('#hero-score', main);
    if (hs && hs.addEventListener) hs.addEventListener('submit', ev => {
      ev.preventDefault(); const v = Math.round(+$('#hero-crs', main).value);
      if (!(v > 0 && v <= 1200)) { $('#hero-crs', main).focus(); return; }
      if (!(store.get('score', null) || {}).total) store.set('quick_score', v); else store.set('score', Object.assign({}, store.get('score', {}), {total: v}));
      const pick = $$('.g-cats .pill', main).find(x => x.getAttribute('aria-pressed') === 'true');
      location.href = 'forecasts.html?type=' + encodeURIComponent(pick ? pick.dataset.t : 'CEC') + '&answer=1#your-answer';
    });
    wireToggles(main);
    const rowsById = {};
    rest.forEach((e, i) => { rowsById['x' + i] = (e.forecast && e.forecast.rows) || []; });
    nextMain.forEach((e, i) => { rowsById['xn' + i] = (e.forecast && e.forecast.rows) || []; });
    wireExplorers(main, rowsById);
    const topById = {};
    rest.forEach((e, i) => { topById['x' + i] = mostLikelyRow((e.forecast && e.forecast.rows) || [], e.forecast && e.forecast.typical_size); });
    nextMain.forEach((e, i) => { topById['xn' + i] = mostLikelyRow((e.forecast && e.forecast.rows) || [], e.forecast && e.forecast.typical_size); });
    wireAdjusters(main, rowsById, topById);
  };

  // ---------- FORECASTS (every type) ----------
  P.forecasts = async function () {
    const [fc, shadow, sc, challengerRecord] = await Promise.all([data('forecasts'), data('challenger').catch(() => null), data('scorecard').catch(() => null), data('challenger_record').catch(() => null)]); const y0 = you();
    const modelContext = {forecasts: fc, challenger: shadow, challengerRecord, scorecard: sc};
    const order = ['Healthcare', 'CEC', 'French', 'PNP', 'Physicians', 'SeniorManagers', 'STEM', 'Trades', 'Education', 'Transport', 'Researchers', 'Military', 'FSW', 'FST', 'General', 'Agriculture'];
    const types = order.filter(t => fc.types[t]);
    const sel = new URLSearchParams(location.search).get('type') || (youCats() && youCats()[0]) || 'Healthcare';
    const initial = types.includes(sel) ? sel : 'Healthcare';
    const ansY = new URLSearchParams(location.search).get('answer') ? y0 : null, ax = fc.types[initial], arows = (ax && ax.next && ax.next.rows) || [], atop = mostLikelyRow(arows, ax && ax.next && ax.next.typical_size);
    let answerHtml = '';
    if (ansY != null && atop) {
      const ap = arows.some(r => r.p_size != null) ? pInvitedRound(ansY, arows) : pInvited(ansY, atop), gap = Math.round(ansY - atop.cutoff);
      const tone = ap >= 0.8 ? 'good' : ap >= 0.3 ? 'close' : 'wait', el = eligibleFor(initial);
      answerHtml = `<div class="verdict ${tone}" id="your-answer" role="status"><b>Your answer for ${esc(ax.name)}: about ${pct(ap)} chance if the next round runs</b>
        <p>With a CRS of ${ansY} and a likely cutoff near ${n0(atop.cutoff)} (${atop.low}–${atop.high}) at ${n0(atop.size)} invitations, you are ${gap >= 0 ? gap + ' points above' : -gap + ' points below'} it.${ax.p_next_draw_week != null ? ` The chance a round of this type runs in the next draw week is ${pct(ax.p_next_draw_week)}.` : ''}${el === false ? ' Your saved profile does not look eligible for this category, so check the rules first.' : ''}</p>
        <p class="small muted">Our estimate, not an IRCC decision. The full forecast by round size is below.</p></div>`;
    }
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>Forecasts for every round type</h1>
      ${answerHtml}
      <p class="lede">The next round's cutoff for each program and category, by round size, with the chance of a round in the next draw week. Pick a type.</p>
      <p class="small muted">Forecasts are estimates, not facts or IRCC announcements. The simulation creates fictional candidate profiles using published pool data and assumptions to explore possible outcomes; they are not actual IRCC records.</p>
      <div class="category-picker"><h2>Choose a category</h2><div class="steps" id="forecast-tabs" role="tablist" aria-label="Round type" aria-orientation="horizontal">${types.map(t => `<button type="button" role="tab" id="forecast-tab-${t}" aria-controls="forecast-panel" aria-selected="${t === initial}" tabindex="${t === initial ? 0 : -1}" data-t="${t}">${esc(typeName(t))}</button>`).join('')}</div></div>
      <section id="forecast-panel" role="tabpanel" tabindex="0" aria-labelledby="forecast-tab-${initial}"><div id="fc-body"></div></section>${adSlot('forecasts')}</div>`;
    const draw = t => {
      const x = fc.types[t]; const rows = (x.next && x.next.rows) || []; const y = eligibleFor(t) === false ? null : y0;
      const top = mostLikelyRow(rows, x.next && x.next.typical_size);
      const hist = x.history || [];
      const isHC = t === 'Healthcare';
      let html = `<div class="split"><div>
        <h2 style="margin-top:8px">${esc(x.name)}</h2>
        <p><span class="conf ${esc(x.confidence)}">${esc(confLabel(x.confidence))}</span></p>
        ${x.last ? `<p>Last round: <b>#${x.last.n}</b> on ${esc(fmtDate(x.last.date, 'y'))}, ${n0(x.last.size)} invited, cutoff <b>${x.last.cutoff}</b>. Rounds in 2026: ${x.rounds_2026}.</p>` : '<p>No round of this type yet.</p>'}
        ${x.p_next_draw_week != null ? `<p>Chance of a round in the next draw week: <b>${pct(x.p_next_draw_week)}</b>.</p>` : ''}
        ${x.next && x.next.models && x.next.models[0] && x.next.models[0].margin != null ? `<p>Projected margin of the headline: <b>±${n1(x.next.models[0].margin)}</b> points (${esc(x.next.models[0].basis)}). Margins may also use errors reconstructed at the actual size or from averages calculated after a round; those are not prospective accuracy measurements.</p>` : ''}
        </div><div class="panel">${top ? `<div class="muted small">Next round${x.next.date ? `, around ${esc(fmtDate(x.next.date, 'y'))}` : ''}, at ${n0(top.size)}</div><div class="score-big num" style="font-size:52px">${n0(top.cutoff)}</div><div class="small muted num">likely ${top.low}–${top.high}</div>${top.low95 != null ? `<div class="small muted num">planning range (95%) ${top.low95}–${top.high95}</div>` : ''}<div class="ruler" data-ruler="fcadj" ${y != null ? `data-you="${y}"` : ''}>${ruler(top, y)}</div>${modelTable(x.next, t, modelContext)}${adjuster('fcadj', rows, top)}` : '<p class="muted">No cutoff forecast for this type.</p>'}</div></div>`;
      const currentShadow = shadow && shadow.schema_version === 1 && shadow.site_generated_at === fc.generated_at_utc;
      const alternatives = currentShadow && shadow.categories && shadow.categories[t];
      const comparison = top && Array.isArray(alternatives) ? alternatives.find(r => r.size === top.size) : null;
      html += `<section class="panel shadow-comparison"><h3>Experimental challenger</h3>
        ${comparison ? `<p>At <b>${n0(top.size)}</b> invitations, the current forecast is <b>${n0(top.cutoff)}</b> and this experimental alternative is <b>${n0(comparison.cutoff)}</b>${comparison.low != null && comparison.high != null ? ` (estimated range ${n1(comparison.low)}–${n1(comparison.high)})` : ' (no estimated range available)'}.</p>
        <p class="small muted">Generated ${esc(fmtDate(String(shadow.generated_at).slice(0, 10), 'y'))} at ${esc(String(shadow.generated_at).slice(11, 16))} UTC and paired with the archived current forecast. It uses prior cutoffs and does not adjust its estimate for draw size. Its future accuracy and range coverage are unverified.</p>`
        : '<p class="small muted">No matching current challenger is available for this category. Older or unmatched comparisons are not shown.</p>'}
        <p class="small muted">This is an experimental estimate, not a fact or an IRCC announcement. It uses previous cutoffs to explore a possible outcome; actual results may differ. It is not immigration advice.</p></section>`;
      if (rows.length) {
        html += `<h3>By round size</h3><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Size</th>${rows[0].p_size != null ? '<th class="r">Chance of this size</th>' : ''}<th class="r">Cutoff</th><th class="r">Estimated range (80%)</th>${rows[0].low95 != null ? '<th class="r">Planning range (95%)</th>' : ''}${y ? '<th class="r">Your chance</th>' : ''}</tr></thead><tbody>${rows.map(r => `<tr><td class="num">${n0(r.size)}</td>${r.p_size != null ? `<td class="r num">${pct(r.p_size)}</td>` : ''}<td class="r num"><b>${n0(r.cutoff)}</b></td><td class="r num">${r.low}–${r.high}</td>${r.low95 != null ? `<td class="r num">${r.low95}–${r.high95}</td>` : ''}${y ? `<td class="r num">${pct(pInvited(y, r))}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;
        const sc = x.next.score_chance;
        if (sc && sc.scores && sc.scores.length) {
          const pick = sc.scores.map((v, i) => [v, sc.p[i]]).filter((_, i, a) => a.length <= 16 || i % 2 === 0);
          html += `<h3>Chance a score is invited if this round happens</h3><div class="tbl" role="region" aria-label="Chance a score is invited, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>CRS score</th>${pick.map(([v]) => `<th class="r num">${n0(v)}</th>`).join('')}</tr></thead><tbody><tr><td>Chance at ${n0(sc.size)} invited</td>${pick.map(([, p]) => `<td class="r num">${pct(p)}</td>`).join('')}</tr></tbody></table></div>
          <p class="small muted">From past forecast misses: ${esc(sc.basis)}. ${x.next.range95 ? `Planning range (95%): ${esc(x.next.range95.basis)}.` : ''}</p>`;
        }
        html += sizeExplorer('fc-' + t, rows, x.name, t);
        if (rows.some(r => r.sandbox != null)) html += simNote(true);
      }
      const tests = x.tests;
      if (tests && Object.keys(tests.common_mae || {}).length) {
        const NM = {repeat_last: 'Repeat the last cutoff', mean_last3: 'Mean of the last 3 cutoffs', median_last4: 'Median of the last 4', last_size_adj: 'Last cutoff, moved for round size', ensemble: 'Statistical ensemble', simulation: 'Pool simulation', avg_sim_ens: 'Average: simulation + statistical ensemble', avg_sim_size: 'Average: simulation + size-moved last cutoff', ev_min: 'Lowest-nominee model', size_gap_eq: 'Size and gap equation (challenger)', combo_pnp: 'PNP combination', combo_pnp_guard: 'PNP combination, rule-change guard', combo_hc: 'Healthcare combination'};
        const yrs = Object.keys(tests.by_year || {});
        const ms = Object.keys(tests.common_mae).sort((a, b) => tests.common_mae[a] - tests.common_mae[b]);
        html += `<h3>Past forecast comparisons</h3><p>Average miss in points on ${tests.common_n} past ${esc(x.name)} round${tests.common_n === 1 ? '' : 's'} where every method made a call. Lower is better. These are retrospective tests, not live forecasts; some settings used later data.</p>
          <div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Method</th><th class="r">All</th>${yrs.map(y => `<th class="r">${y}</th>`).join('')}</tr></thead><tbody>${ms.map(m => `<tr${m === x.method_id ? ' class="you"' : ''}><td>${esc(NM[m] || m)}${m === x.method_id ? ' <b>(used)</b>' : ''}</td><td class="r num">${n1(tests.common_mae[m])}</td>${yrs.map(y => `<td class="r num">${tests.by_year[y][m] != null ? n1(tests.by_year[y][m]) : ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
          ${tests.common_n < 3 ? '<p class="small" style="color:var(--forecast)">Fewer than 3 rounds: too few to reliably compare methods for this category.</p>' : ''}
          <p class="small muted">Simulation tests use the actual round size and settings tuned using later data. Excluding rounds where the simulated eligible pool is too small can bias comparisons.${x.tests_note ? ' ' + esc(x.tests_note) : ''}</p>`;
      }
      if (isHC && fc.healthcare && fc.healthcare.by_week && fc.healthcare.by_week.length) {
        const bw = fc.healthcare.by_week;
        // chance for a score from a whole-point cutoff distribution: cutoff below it, or at it (ties count half, as everywhere on the site)
        // a tie at the cutoff is won by a profile submitted before the round's tie-break time: with the visitor's profile date, the share of
        // past healthcare rounds whose tie-break came that long before the round (smoothed, +0.5 / +1); without it, half
        const pDate = store.get('profile_date', null), lags = fc.healthcare.tie_lags_days || [];
        const tieW = d => pDate && lags.length ? (lags.filter(l => l <= (new Date(d) - new Date(pDate)) / 864e5).length + 0.5) / (lags.length + 1) : 0.5;
        const chAt = (pm, sc, w = 0.5) => pm ? Object.entries(pm).reduce((t, [c, p]) => t + (+c < sc ? p : +c === sc ? p * w : 0), 0) : null;
        const cols = !(bw[0] && bw[0].pmf) ? [] : y != null ? [y] : [480, 490, 500, 510];   // no columns until the data carries distributions
        const cell = (b, sc) => { const w = tieW(b.date), c = chAt(b.pmf, sc, w); if (c == null) return '<td class="r num">–</td>';
          return `<td class="r num">${pct(c)}</td>`; };
        // cutoff at cumulative chance q of the whole-point distribution (all round sizes)
        const qAt = (pm, q) => { if (!pm) return null; let t = 0; for (const [c, p] of Object.entries(pm).sort((a, b) => a[0] - b[0])) { t += p; if (t >= q) return +c; } return null; };
        const band = (pm, a, b) => pm ? `${qAt(pm, a)}–${qAt(pm, b)}` : '–';
        html += `<h3>Healthcare in the coming draw weeks (if a round runs that week)</h3><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Week of</th><th class="r">Cutoff at 3,500</th><th class="r">Middle half of likely outcomes (all round sizes)</th><th class="r">8 in 10 likely outcomes (all round sizes)</th>${cols.map(sc => `<th class="r">Chance ${y != null ? 'your ' : 'a '}${sc} is invited</th>`).join('')}<th class="r">Chance the next healthcare round falls that week</th></tr></thead><tbody>${bw.map(b => `<tr><td>${esc(fmtDate(b.date, 'y'))}</td><td class="r num"><b>${n0(b.cut3500)}</b></td><td class="r num">${band(b.pmf, 0.25, 0.75)}</td><td class="r num">${band(b.pmf, 0.10, 0.90)}</td>${cols.map(sc => cell(b, sc)).join('')}<td class="r num">${pct((fc.healthcare.p_round_in_week || {})[b.main_date])}</td></tr>`).join('')}</tbody></table></div>
          <p class="small muted">${!cols.length ? '' : (y != null ? `Chances are for your score of ${y} (from the calculator). ` : 'Chances are shown for a few scores; enter yours in the calculator to see your own. ') + `They cover every likely round size (IRCC picks the size), not only the 3,500 beside them. IRCC invites tied candidates whose profile was submitted before the round's tie-break time. <label>Your profile submission date <input type="date" id="hc-pdate" value="${esc(pDate || '')}"></label> ${pDate ? '(ties use the gaps IRCC left in past healthcare rounds). ' : '(without it, ties count half). '}`}Cutoffs rise week by week because the pool keeps gaining high scorers between rounds.</p>`;
        // what moves the next cutoff, with how often IRCC did it: round size (from past sizes) and which week it runs
        const szr = ((x.next && x.next.rows) || []).filter(r => r.p_size >= 0.02), wkr = bw.filter(b => ((fc.healthcare.p_round_in_week || {})[b.main_date] || 0) > 0);
        if (szr.length || wkr.length) html += `<h3>What could move the next healthcare cutoff</h3><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>If…</th><th class="r">How likely</th><th class="r">Cutoff</th></tr></thead><tbody>${szr.map(r => `<tr><td>IRCC invites ${r.size.toLocaleString('en-CA')}</td><td class="r num">${pct(r.p_size)}</td><td class="r num">${n0(r.cutoff)}</td></tr>`).join('')}${wkr.map(b => `<tr><td>The round runs the week of ${esc(fmtDate(b.date, 'y'))} (3,500 invited)</td><td class="r num">${pct(fc.healthcare.p_round_in_week[b.main_date])}</td><td class="r num">${n0(b.cut3500)}</td></tr>`).join('')}</tbody></table></div>
          <p class="small muted">How likely: round sizes from IRCC's past healthcare rounds; weeks from IRCC's draw calendar. Not yet measured from published data: a CEC round earlier the same week, a surge of new high-scoring profiles, and French rounds taking candidates who also qualify for healthcare.</p>`;
        const e = {type: 'Healthcare', forecast: x.next, margin: x.margin, method: x.method, confidence: x.confidence};
        html += `<button class="btn quiet" data-toggle="hcx" aria-expanded="false" aria-controls="hcx">How we got this</button><div class="detail" id="hcx" hidden>${explainType(e, null, {hc: fc.healthcare})}</div>`;
      }
      if (hist.length) {
        html += `<h3>Past cutoffs since 2024</h3>${lineChart([{name: 'Cutoff', color: 'var(--confirmed)', points: hist.map(h => ({x: h.date, y: h.cutoff, label: `${h.cutoff} (${n0(h.size)} invited)`}))}], {label: `${x.name} cutoffs since 2024`, hline: y0, hlineLabel: y0 ? `You ${y0}` : ''})}`;
        html += `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Date</th><th class="r">Invited</th><th class="r">Cutoff</th></tr></thead><tbody>${hist.slice().reverse().slice(0, 12).map(h => `<tr><td>${esc(fmtDate(h.date, 'y'))}</td><td class="r num">${n0(h.size)}</td><td class="r num">${h.cutoff}</td></tr>`).join('')}</tbody></table></div>`;
      }
      $('#fc-body').innerHTML = html;
      wireToggles($('#fc-body'));
      const ex = {}; ex['fc-' + t] = rows; wireExplorers($('#fc-body'), ex);
      if (top) wireAdjusters($('#fc-body'), {fcadj: rows}, {fcadj: top});
      history.replaceState(null, '', '?type=' + t);
    };
    wireTabs($('#forecast-tabs'), 'data-t', initial, draw);
  };

  // ---------- LOOK BACK ----------
  P.lookback = async function () {
    const wb = await data('wayback');
    const challengerRecord = await data('challenger_record').catch(() => null);
    const challenger = challengerRecord && Array.isArray(challengerRecord.rounds) ? challengerRecord.rounds : [];
    const weeks = wb.weeks.slice().reverse();
    const sel = new URLSearchParams(location.search).get('week') || weeks[0].monday;
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>Look back</h1>
      <p class="lede">Explore completed weeks with recorded rounds or saved week forecasts. Live calls are forecasts saved at the time. Backtests are retrospective re-runs, not live calls; historical publication times and some input vintages have not been independently verified.</p>
      <div class="grid2" style="max-width:520px"><div><label for="wk">Week</label><select id="wk">${weeks.map(w => `<option value="${w.monday}"${w.monday === sel ? ' selected' : ''}>Week of ${esc(fmtDate(w.monday, 'y'))} (${w.rounds.length} round${w.rounds.length > 1 ? 's' : ''})</option>`).join('')}</select></div>
      <div style="display:flex;gap:8px;align-items:flex-end"><button class="btn" id="prev">Earlier</button><button class="btn" id="next">Later</button></div></div>
      <div id="wk-body" style="margin-top:18px"></div>${adSlot('lookback')}
      <h2>Explore saved forecast accuracy</h2>
      <p class="muted">Filter forecasts recorded before completed rounds. Summary statistics use forecasts at the actual invitation size, size-independent forecasts, and challenger estimates interpolated between saved sizes; other sizes remain in the table for context. Backtests are excluded.</p>
      <div class="panel"><div class="explorer-controls">
        <div><label for="history-type">Category</label><select id="history-type"><option value="">All categories</option></select></div>
        <div><label for="history-model">Model</label><select id="history-model"><option value="">All models</option></select></div>
        <div><label for="history-year">Year</label><select id="history-year"><option value="">All years</option></select></div>
      </div></div><div id="history-results" aria-live="polite"></div></div>`;
    const draw = m => {
      const w = weeks.find(x => x.monday === m); if (!w) return;
      let h = `<h2 style="margin-top:0">Week of ${esc(fmtRange(w.monday, addDays(w.monday, 4)))}</h2>`;
      if (w.week_call) h += `<h3>Chances saved before the week</h3><p class="small muted">Saved ${esc(String(w.week_call.made_at).replace('T', ' '))} ET. Outcomes reflect rounds recorded at the latest update and may change if IRCC data arrives late.</p><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Type</th><th class="r">Chance</th><th>Recorded outcome</th></tr></thead><tbody>${Object.entries(w.week_call.probs).filter(([k]) => k !== 'any_other_category').sort((a, b) => b[1] - a[1]).map(([k, v]) => `<tr><td>${esc(typeName(k))}</td><td class="r num">${pct(v)}</td><td>${w.rounds.some(r => r.type === k) ? 'Round recorded' : 'No round recorded'}</td></tr>`).join('')}</tbody></table></div>`;
      if (!w.rounds.length) h += '<p>No confirmed round is recorded for this week in the data available at the last update.</p>';
      h += `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Round</th><th>Date</th><th>Type</th><th class="r">Invited</th><th class="r">Actual cutoff</th><th class="r">Live call (saved before)</th><th class="r">Backtest call</th><th class="r">Miss</th></tr></thead><tbody>` +
        w.rounds.map(r => {
          const lv = r.live, bt = r.backtest; const miss = lv ? lv.error : bt ? bt.error : null;
          return `<tr><td>#${r.n}</td><td>${esc(fmtDate(r.date, 'day'))}</td><td>${esc(typeName(r.type))}</td><td class="r num">${n0(r.size)}</td><td class="r num"><b>${r.cutoff}</b></td><td class="r num">${lv ? `${n1(lv.forecast)} <span class="muted">(${n0(lv.low)}–${n0(lv.high)})</span>` : '<span class="muted">none</span>'}</td><td class="r num">${bt ? n1(bt.forecast) : '<span class="muted">none</span>'}</td><td class="r num">${miss != null ? (miss > 0 ? '+' : '') + n1(miss) : ''}</td></tr>`;
        }).join('') + `</tbody></table></div><p class="small muted">Miss = forecast minus actual (live call when there is one, otherwise backtest). Positive means we said higher than IRCC's cutoff.</p>`;
      if (w.rounds.length) h += `<h3>Saved model comparisons</h3>${sideBySide(w.rounds, {id: 'archive', challenger})}`;
      $('#wk-body').innerHTML = h;
      wireToggles($('#wk-body'));
      $('#wk').value = m; history.replaceState(null, '', '?week=' + m);
    };
    $('#wk').addEventListener('change', e => draw(e.target.value));
    $('#prev').addEventListener('click', () => { const i = weeks.findIndex(x => x.monday === $('#wk').value); if (i < weeks.length - 1) draw(weeks[i + 1].monday); });
    $('#next').addEventListener('click', () => { const i = weeks.findIndex(x => x.monday === $('#wk').value); if (i > 0) draw(weeks[i - 1].monday); });
    draw(weeks.some(x => x.monday === sel) ? sel : weeks[0].monday);
    const records = weeks.flatMap(w => w.rounds.flatMap(r => {
      const saved = (r.models || []).filter(m => Number.isFinite(m.forecast) && Number.isFinite(m.error))
        .map(m => ({round: r, model: m, exact: m.size_used === 'any' || Number(m.size_used) === r.size,
          comparable: m.conditional_scenario === false && (m.size_used === 'any' || Number(m.size_used) === r.size)}));
      const c = challenger.find(x => x.status === 'scored' && String(x.round) === String(r.n) && x.date === r.date &&
        x.type === r.type && x.size === r.size && x.actual === r.cutoff);
      if (c) saved.push({round: r, exact: true, comparable: true, model: {source: 'Experimental challenger (research)', size_used: c.size_basis === 'size_independent' ? 'any' : String(c.size), size_basis: c.size_basis,
        forecast: c.challenger, error: c.challenger_error, in_range: c.challenger_in_range}});
      return saved;
    }))
      .sort((a, b) => b.round.date.localeCompare(a.round.date) || b.round.n - a.round.n);
    const typeSelect = $('#history-type'), modelSelect = $('#history-model'), yearSelect = $('#history-year');
    const addOptions = (select, values, label) => {
      select.innerHTML += values.map(v => `<option value="${esc(v)}">${esc(label(v))}</option>`).join('');
    };
    addOptions(typeSelect, [...new Set(records.map(x => x.round.type))].sort(), typeName);
    addOptions(modelSelect, [...new Set(records.map(x => x.model.source))].sort(), String);
    addOptions(yearSelect, [...new Set(records.map(x => x.round.date.slice(0, 4)))].sort().reverse(), String);
    const drawHistory = () => {
      const selected = records.filter(x => (!typeSelect.value || x.round.type === typeSelect.value) &&
        (!modelSelect.value || x.model.source === modelSelect.value) &&
        (!yearSelect.value || x.round.date.slice(0, 4) === yearSelect.value));
      const comparable = selected.filter(x => x.comparable);
      const covered = comparable.filter(x => typeof x.model.in_range === 'boolean');
      const mean = values => values.reduce((sum, value) => sum + value, 0) / values.length;
      $('#history-results').innerHTML = `<p role="status">${n0(selected.length)} saved forecast${selected.length === 1 ? '' : 's'}; ${n0(comparable.length)} comparable at the actual size, interpolated, or size-independent.</p>
        ${comparable.length ? `<div class="explorer-summary">
          <section class="panel"><b>Average absolute miss</b><div class="num">${n1(mean(comparable.map(x => Math.abs(x.model.error))))} points</div></section>
          <section class="panel"><b>Average signed miss</b><div class="num">${n1(mean(comparable.map(x => x.model.error)))} points</div></section>
          <section class="panel"><b>Inside saved range</b><div class="num">${covered.length ? `${n0(covered.filter(x => x.model.in_range).length)} of ${n0(covered.length)}` : 'No saved ranges'}</div></section>
        </div>` : '<p>No comparable saved forecasts for these filters.</p>'}
        ${selected.length ? `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Round</th><th>Category</th><th>Model</th><th class="r">Actual size</th><th class="r">Saved size</th><th class="r">Forecast</th><th class="r">Actual</th><th class="r">Saved margin</th><th class="r">Miss</th></tr></thead><tbody>${selected.map(({round: r, model: m, comparable}) => `<tr><td>#${n0(r.n)}<br><span class="small muted">${esc(fmtDate(r.date, 'y'))}</span></td><td>${esc(typeName(r.type))}</td><td>${esc(m.source)}${m.conditional_scenario === true ? ' (scenario selected using later events)' : m.conditional_scenario == null && m.source !== 'Experimental challenger (research)' ? ' (scenario status unknown)' : ''}</td><td class="r num">${n0(r.size)}</td><td class="r num">${m.size_used === 'any' ? 'any' : esc(m.size_used)}${m.size_basis === 'interpolated' ? ' (interpolated)' : ''}${comparable ? '' : ' *'}</td><td class="r num">${n1(m.forecast)}</td><td class="r num">${n1(r.cutoff)}</td><td class="r num">${m.margin != null ? '±' + n1(m.margin) : 'not saved'}</td><td class="r num">${comparable ? `${m.error > 0 ? '+' : ''}${n1(m.error)}` : 'Not comparable'}</td></tr>`).join('')}</tbody></table></div>` : ''}
        <p class="small muted">* Different size or scenario selected using later events (or unknown): excluded from summary statistics. Miss = forecast minus actual. Experimental challenger results may combine different versions and are descriptive only. Figures count saved forecasts, not unique rounds; small samples do not establish future accuracy.</p>`;
    };
    [typeSelect, modelSelect, yearSelect].forEach(el => el.addEventListener('change', drawHistory));
    drawHistory();
  };

  // ---------- POOL ----------
  P.pool = async function () {
    const pool = await data('pool'); const y = you();
    const L = pool.latest; const order = pool.bands.slice().reverse();
    const bandOf = s => { for (const b of pool.bands) { const [a, c] = b.split('-').map(Number); if (s >= a && s <= c) return b; } return null; };
    let aboveMin = 0, aboveMax = 0;
    if (y) {
      for (const b of pool.bands) {
        const [a, c] = b.split('-').map(Number);
        if (a > y) aboveMin += L.bands[b];
        if (c > y) aboveMax += L.bands[b];
      }
    }
    const main = $('#main');
    main.innerHTML = `<div class="wrap"><h1>The Express Entry pool</h1>
      <p class="lede">IRCC publishes how many candidates are in each score band. Latest: <b>${n0(L.total)}</b> candidates as of ${esc(fmtDate(L.asof, 'y'))}.</p>
      ${y ? `<div class="note">${aboveMin === aboveMax ? `<b>${n0(aboveMin)}</b>` : `Between <b>${n0(aboveMin)} and ${n0(aboveMax)}</b>`} candidates had a higher score than your ${y} on ${esc(fmtDate(L.asof, 'y'))}, across all programs and categories. IRCC publishes totals by score band, not the distribution within each band; candidates tied at your score cannot be counted separately. Category eligibility and tie-breaking are not shown here.</div>` : ''}
      <h2>Candidates by score band</h2>${barsChart(order.map(b => ({label: b, value: L.bands[b], highlight: y && bandOf(y) === b})), {label: 'Candidates by CRS band', labelW: 80})}
      ${pool.fit ? (() => { const F = pool.fit, A = F.all, pts = F.edges.map(e => A.points[String(e)]).filter(Boolean), avg = k => pts.reduce((t, q) => t + q[k], 0) / pts.length, p = {median: avg('median'), p80: avg('p80'), baseline_median: avg('baseline_median')}, rows = F.rows.slice(-8).reverse(); return `<h2>How closely our simulated pool matches IRCC's</h2>
      <p>Before each IRCC snapshot, the pool simulation projects every score band using only data IRCC had already published. Across <b>${A.snapshots}</b> snapshots since ${esc(fmtDate(F.since, 'y'))}, the projected pool matched IRCC's band shares by <b>${A.match_pct}%</b> (median); simply repeating the previous snapshot matched ${A.baseline_match_pct}%. Measured in CRS points, the count of people above each of the ${F.edges.join(', ')} lines was off by a median of <b>${n1(p.median)}</b> points on average across those lines (80% of snapshots within ${n1(p.p80)}), against ${n1(p.baseline_median)} for repeating the previous snapshot.</p>
      <div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Snapshot</th><th class="r">Match</th>${F.edges.map(e => `<th class="r">Above ${e}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr><td>${esc(fmtDate(r.asof || r.date, 'y'))}</td><td class="r num">${r.match_pct}%</td>${F.edges.map(e => `<td class="r num">${r.points[e] > 0 ? '+' : ''}${n1(r.points[e])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="small muted">"Above" columns are the error, in CRS points, in the number of people above that score. Plus means the simulation had more people above it than IRCC, which would push its cutoff up. This checks the whole pool only: IRCC does not publish the pool by category, so category accuracy is measured by round cutoffs in the <a href="record.html">track record</a>, and by who gets invited (below). Averaged over ${F.seeds.length} simulation seeds.</p>
      ${F.category_shares && Object.keys(F.category_shares).length ? (() => { const y = Object.keys(F.category_shares).sort().pop(), C = F.category_shares[y], pc = v => `${n1(100 * v)}%`; return `<h3>Who gets invited, by category eligibility (${esc(y)})</h3>
      <p>IRCC publishes how many of each year's invitations, PNP left out, went to candidates eligible for each category, whatever round invited them. Each row is that category's share of the invitations in the year's <i>other</i> rounds (its own rounds invite only eligible candidates)${C.partial ? `. The simulation replays the rounds from ${esc(fmtDate(C.rounds_from, 'y'))} to ${esc(fmtDate(C.rounds_to, 'y'))}; IRCC's figure covers the whole year` : ''}.</p>
      <div class="tbl" role="region" aria-label="Data table" tabindex="0"><table><thead><tr><th>Eligible for</th><th class="r">Simulation</th><th class="r">IRCC</th></tr></thead><tbody>${Object.entries(C.other_rounds).map(([c, v]) => `<tr><td>${esc(typeName(c))}</td><td class="r num">${pc(v.sim)}</td><td class="r num">${pc(v.ircc)}</td></tr>`).join('')}<tr><td>At least one category (all rounds)</td><td class="r num">${pc(C.union.sim)}</td><td class="r num">${pc(C.union.ircc)}</td></tr></tbody></table></div>`; })() : ''}`; })() : ''}
      ${pool.fit && pool.fit.coherence && (pool.fit.coherence.rows || []).some(r => r.headline) ? `<h3>Do the forecasts fit the simulated pool?</h3>
      <p>For each forecast: how many eligible candidates the simulation holds at or above the published cutoff just before that round, against the round size. A forecast that fits its pool has about as many as the round invites. The gap is how many eligible candidates the pool would need to gain (+) or lose (−) for that cutoff to hold; one point's worth of candidates (those exactly at the cutoff) is the noise level.</p>
      <div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Forecast</th><th class="r">Cutoff</th><th class="r">Round size</th><th class="r">Simulated at or above</th><th class="r">Gap</th><th class="r">One point</th></tr></thead><tbody>${pool.fit.coherence.rows.filter(r => r.headline).map(r => `<tr><td>${esc(typeName(r.type))}${r.what !== 'published' ? ` (${esc(r.what)} case)` : ''}, ${esc(fmtDate(r.date, 'y'))}</td><td class="r">${n1(r.cutoff)}</td><td class="r">${n0(r.size)}</td><td class="r">${n0(r.count)}${r.approx ? '*' : ''}</td><td class="r">${r.gap > 0 ? '+' : ''}${n0(r.gap)}</td><td class="r">${n0(r.tie_band)}</td></tr>`).join('')}</tbody></table></div>
      <p class="small muted">The healthcare forecast averages the simulation with an equation model, so its cutoff can sit away from the simulation's own pool; this shows by how much. * Between the simulated round sizes, estimated on a log-size line.</p>` : ''}
      <h2>How the top of the pool has changed</h2><p class="muted">Candidates at 501 and above, 451 to 500, and 401 to 450, at each IRCC snapshot since 2023.</p>
      ${lineChart([
        {name: '501 and above', color: 'var(--ink)', points: pool.series.map(s => ({x: s.date, y: s['501-600'] + s['601-1200']}))},
        {name: '451 to 500', color: 'var(--you)', points: pool.series.map(s => ({x: s.date, y: ['491-500', '481-490', '471-480', '461-470', '451-460'].reduce((t, b) => t + s[b], 0)}))},
        {name: '401 to 450', color: 'var(--muted)', dash: true, points: pool.series.map(s => ({x: s.date, y: ['441-450', '431-440', '421-430', '411-420', '401-410'].reduce((t, b) => t + s[b], 0)}))}
      ], {label: 'Pool bands over time', yMin: 0, yFmt: v => (v / 1000) + 'k'})}
      <p class="small muted">Since Nov 3, 2026 many candidates gained points for Canadian work in high-wage jobs or job offers, so the 501+ group jumped.</p>
      <h2>Total pool</h2>${lineChart([{name: 'Total candidates', color: 'var(--ink)', points: pool.series.map(s => ({x: s.date, y: s.total}))}], {label: 'Total pool', yMin: 0, yFmt: v => (v / 1000) + 'k'})}</div>`;
  };

  // ---------- TRACK RECORD ----------
  // One row per live call: our saved range (band), our call (tick) and IRCC's cutoff (dot), each on its own scale so
  // a 400 French round and a 700 PNP round both stay readable. Calls made for another size are drawn but marked.
  function liveCallsChart(rows, comparable) {
    const calls = rows.filter(r => r.forecast != null && Number.isFinite(r.actual));
    if (!calls.length) return '';
    const W = 300, X0 = 10, X1 = 290;
    const body = calls.map(r => {
      const hasRange = r.low != null && r.high != null, ok = comparable(r);
      const pts = [r.actual, r.forecast].concat(hasRange ? [r.low, r.high] : []);
      const pad = Math.max(5, (Math.max(...pts) - Math.min(...pts)) * 0.25), a = Math.min(...pts) - pad, b = Math.max(...pts) + pad;
      const X = v => X0 + (v - a) / (b - a) * (X1 - X0);
      const inside = hasRange && r.actual >= r.low && r.actual <= r.high;
      const verdict = !ok ? 'not comparable (forecast for another round size)' : !hasRange ? 'no saved range' : inside ? 'inside our range' : `outside our range by ${n1(r.actual < r.low ? r.low - r.actual : r.actual - r.high)}`;
      const label = `Round #${r.round}, ${typeName(r.type)}: IRCC cutoff ${r.actual}, our call ${n1(r.forecast)}${hasRange ? `, range ${n0(r.low)} to ${n0(r.high)}` : ''}, ${verdict}`;
      return `<div class="call-row"><p class="small"><b>#${r.round} ${esc(typeName(r.type))}</b>${r.date ? ` · ${esc(fmtDate(r.date, 'y'))}` : ''} · <span class="${!ok || !hasRange ? 'muted' : inside ? 'ok' : 'bad'}">${esc(verdict)}</span></p>
        <svg class="chart" viewBox="0 -8 ${W} 56" role="img" aria-label="${esc(label)}"><line x1="${X0}" x2="${X1}" y1="22" y2="22" stroke="var(--line)"/>
        ${hasRange ? `<rect x="${X(r.low)}" y="14" width="${Math.max(2, X(r.high) - X(r.low))}" height="16" rx="3" fill="var(--forecast-fill)" opacity="${ok ? .55 : .25}"/>` : ''}
        <line x1="${X(r.forecast)}" x2="${X(r.forecast)}" y1="10" y2="34" stroke="var(--forecast)" stroke-width="3"${ok ? '' : ' stroke-dasharray="3 2"'}/>
        <circle cx="${X(r.actual)}" cy="22" r="6" fill="var(--confirmed)" stroke="var(--surface)" stroke-width="2"/>
        <text x="${X(r.actual)}" y="44" text-anchor="${X(r.actual) < 40 ? 'start' : X(r.actual) > 260 ? 'end' : 'middle'}">IRCC ${r.actual}</text>
        <text x="${X(r.forecast)}" y="7" text-anchor="${X(r.forecast) < 40 ? 'start' : X(r.forecast) > 260 ? 'end' : 'middle'}" style="fill:var(--forecast)">Our call ${n1(r.forecast)}</text></svg></div>`;
    }).join('');
    return `<h3>Each live call against IRCC's cutoff</h3><div class="call-rows">${body}</div>
      <div class="legend"><span><span class="key" style="background:var(--forecast-fill)"></span>Our saved range</span><span><span class="key" style="background:var(--forecast)"></span>Our call</span><span><span class="key" style="background:var(--confirmed);border-radius:50%"></span>IRCC cutoff</span></div>
      <p class="small muted">Each row has its own points scale. Misses are shown as they happened; the table above has the same numbers.</p>`;
  }
  P.liveCallsChart = liveCallsChart;
  P.record = async function () {
    const [sc, fc] = await Promise.all([data('scorecard'), data('forecasts')]);
    const main = $('#main');
    const yrs = Object.keys(sc.backtest_summary);
    const types = [...new Set([...Object.keys(fc.types), ...yrs.flatMap(y => Object.keys(sc.backtest_summary[y]))])].sort();
    const comparable = r => sameForecastSize(r.size_used, r.size) &&
      Object.prototype.hasOwnProperty.call(r, 'scenario') && (r.scenario == null || (typeof r.scenario === 'string' && !r.scenario.trim()));
    main.innerHTML = `<div class="wrap"><h1>Track record</h1>
      <p class="lede">Compare saved live calls with confirmed rounds, misses included. Backtests are retrospective re-runs, not live calls; historical publication times and some input vintages have not been independently verified.</p>
      <h2>Live calls</h2>${sc.live.filter(r => r.forecast != null).length ? `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Round</th><th>Type</th><th class="r">Invited</th><th class="r">Actual</th><th class="r">Our call</th><th class="r">Range</th><th class="r">Miss</th><th>Inside range?</th><th>Saved</th></tr></thead><tbody>${sc.live.filter(r => r.forecast != null).map(r => `<tr><td>#${r.round}</td><td>${esc(typeName(r.type))}</td><td class="r num">${n0(r.size)}</td><td class="r num"><b>${r.actual}</b></td><td class="r num">${n1(r.forecast)}${r.size_used && !sameForecastSize(r.size_used, r.size) ? `<br><span class="small muted">at size ${n0(+r.size_used)}</span>` : ''}</td><td class="r num">${r.low != null && r.high != null ? `${n0(r.low)}–${n0(r.high)}` : 'Not saved'}</td><td class="r num">${comparable(r) && Number.isFinite(r.error) ? `${r.error > 0 ? '+' : ''}${n1(r.error)}` : 'Not comparable'}</td><td>${!comparable(r) ? 'Not comparable' : r.in_range === true || r.in_range === 'True' ? '<span class="ok">Yes</span>' : r.in_range === false || r.in_range === 'False' ? '<span class="bad">No</span>' : 'Not available'}</td><td class="small">${esc(String(r.made_at).slice(0, 10))}</td></tr>`).join('')}</tbody></table></div>` : '<p>No live calls scored yet.</p>'}
      ${liveCallsChart(sc.live, comparable)}
      <p class="small muted">Comparisons require the actual invitation size or a size-independent forecast, and no scenario selected using later events. The live record is short because the current models started on Oct 28, 2026.</p>
      <h2>Backtests by round type</h2><div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Type</th>${yrs.map(y => `<th class="r">${y}: average miss</th><th class="r">${y}: within 5</th><th class="r">${y}: rounds</th>`).join('')}</tr></thead><tbody>${types.map(t => `<tr><td>${esc(typeName(t))}</td>${yrs.map(y => { const s = sc.backtest_summary[y][t]; return s ? `<td class="r num">${n1(s.mae)}</td><td class="r num">${pct(s.within5)}</td><td class="r num">${s.n}</td>` : '<td></td><td></td><td></td>'; }).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="small muted">These backtests are of the statistical ensemble (the bt25 walk-forward), not of the headline method each type uses; every method is compared in the next table. Small samples cannot establish reliable accuracy. Blank cells mean no backtest result for that category and year.</p>
      <h2>Every method, every round type</h2><p class="muted">Walk-forward test on IRCC's rounds since April 2025: average miss in points of each method (lower is better). The method each type uses is highlighted.</p><div id="alltests"></div>
      <h2>Backtest calls against IRCC's cutoffs</h2><div id="btc"></div>
      <h2>Notes</h2><ul>${sc.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul></div>`;
    const draw = t => {
      const r = sc.backtest.filter(x => x.type === t);
      return `<h3>${esc(typeName(t))}</h3>` + lineChart([{name: 'IRCC cutoff', color: 'var(--confirmed)', points: r.map(x => ({x: x.date, y: x.actual}))}, {name: 'Backtest call', color: 'var(--forecast)', hollow: true, dotsOnly: true, points: r.map(x => ({x: x.date, y: x.forecast, label: `${n1(x.forecast)} (miss ${n1(x.error)})`}))}], {label: t + ' backtest'});
    };
    $('#btc').innerHTML = ['CEC', 'Healthcare', 'French'].map(draw).join('');
    const NM = {repeat_last: 'Repeat last', mean_last3: 'Mean of last 3', median_last4: 'Median of last 4', last_size_adj: 'Last, moved for size', ensemble: 'Statistical ensemble', simulation: 'Pool simulation', avg_sim_ens: 'Simulation + ensemble', avg_sim_size: 'Simulation + size-moved', size_gap_eq: 'Size and gap equation', combo_pnp: 'PNP combination', combo_pnp_guard: 'PNP combination, rule-change guard', combo_hc: 'Healthcare combination'};
    const ms = Object.keys(NM);
    const ts = Object.entries(fc.types);
    $('#alltests').innerHTML = `<div class="tbl" role="region" aria-label="Data table, scroll horizontally for more columns" tabindex="0"><table><thead><tr><th>Type</th><th class="r">Rounds</th>${ms.map(m => `<th class="r">${esc(NM[m])}</th>`).join('')}</tr></thead><tbody>${ts.map(([t, x]) => `<tr><td>${esc(typeName(t))}</td><td class="r num">${x.tests ? x.tests.n_rounds : 0}</td>${ms.map(m => { const test = x.tests || {}; const v = (test.common_mae || {})[m] != null && test.common_n >= 3 ? test.common_mae[m] : (test.methods && test.methods[m] ? test.methods[m].mae : null); return `<td class="r num"${m === x.method_id ? ' style="background:#EEF2FE;font-weight:700"' : ''}>${v != null ? n1(v) : ''}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>
      <p class="small muted">When enough comparable rounds are available, results use the rounds shared by the compared methods; otherwise each method uses its own available rounds. Small categories have too few rounds for reliable comparisons. Simulation tests use actual round sizes and settings tuned using later data; excluding rounds with too few simulated eligible candidates can bias results.</p>`;
  };

  // ---------- HOW IT WORKS ----------
  P.how = async function () {
    $('#main').innerHTML = `<div class="wrap"><h1>How our forecasts work</h1>
      <p class="lede">DrawSight combines published IRCC information with statistical models and simulated pools. Here is what that means for an estimate you see on this site.</p>
      <h2>What goes into a forecast?</h2>
      <p>We use <a href="https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry/rounds-invitations.html">IRCC's published invitation rounds</a> and pool information. The <a href="pool.html">pool page</a> shows the date of the latest published snapshot: it groups candidates into score bands and does not reveal who is eligible for each category.</p>
      <p>Some estimates use statistical models based on past results. Others use fictional candidate profiles constructed from published data and assumptions. These profiles are not IRCC records, and matching a published score band does not prove that the simulated people or their category eligibility match the real pool.</p>
      <h2>Why show different invitation sizes?</h2>
      <p>IRCC decides the round type and how many invitations to issue. DrawSight compares possible sizes because a cutoff estimate depends on that choice; a result for one size is not a prediction that IRCC will choose it. Compare scenarios for the same category and date, and treat missing scenarios as unavailable rather than extrapolating them.</p>
      <h2>How to judge an estimate</h2>
      <p>Use the <a href="lookback.html">past-week explorer</a> and <a href="record.html">track record</a> to compare saved forecasts with confirmed outcomes. A forecast saved before a draw is different from a backtest on historical data. When comparing cutoff errors, use a forecast for the actual invitation size where possible: for example, an estimate of 500 followed by a cutoff of 510 has an absolute error of 10 points, but that one result does not establish future accuracy.</p>
      <p>Some historical comparisons use reconstructed forecasts or settings informed by later data. They are useful for exploration, not proof of performance on a genuinely unseen future period. Small category histories also make comparisons less reliable.</p>
      <h2>Limits and updates</h2>
      <p>Ranges and chances depend on assumptions and past data, not guarantees. Reducing random simulation noise does not remove model uncertainty or prove that a forecast is accurate. The estimates do not account for IRCC's tie-breaking dates or establish individual eligibility.</p>
      <p>When a simulation rebuild cannot be completed, DrawSight retains the previous standing simulation results instead of presenting incomplete work as a new verified result. Check the site's update and review notices before relying on a forecast; IRCC can change rules or draw patterns without warning.</p>
      <p>DrawSight is independent and does not provide immigration or legal advice. Check <a href="https://www.canada.ca/en/immigration-refugees-citizenship/services/immigrate-canada/express-entry.html">IRCC's current Express Entry information</a> for your circumstances.</p></div>`;
  };
  P.changelog = async function () {
    $('#main').innerHTML = '<div class="wrap"><h1>Explore DrawSight</h1><p>See <a href="forecasts.html">forecasts</a> or explore <a href="lookback.html">past results</a>.</p></div>';
  };
})();
