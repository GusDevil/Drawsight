(function () {
  'use strict';
  const $ = selector => document.querySelector(selector);
  const amounts = [...document.querySelectorAll('.support-amount')];
  const custom = $('#support-custom-amount');
  const start = $('#support-continue');
  const form = $('#support-payment');
  const pay = $('#support-pay');
  const status = $('#support-status');
  const hosted = $('#support-hosted-link');
  if (!start || !form || !custom) return;

  let amount = 1000;
  let stripe, elements;
  const dollars = cents => (cents / 100).toLocaleString('en-CA', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const setStatus = message => { status.textContent = message; };
  function setAmount(value) {
    amount = value;
    pay.textContent = `Pay $${dollars(amount)} CAD`;
    hosted.href = `https://buy.stripe.com/28E4gs4tueNW90R6i8fYY00?prefilled_amount=${amount}`;
  }
  amounts.forEach(button => button.addEventListener('click', () => {
    amounts.forEach(item => {
      const selected = item === button;
      item.classList.toggle('is-selected', selected);
      item.setAttribute('aria-pressed', String(selected));
    });
    custom.value = '';
    custom.removeAttribute('aria-invalid');
    setAmount(Number(button.dataset.amount));
    setStatus('');
  }));
  custom.addEventListener('input', () => {
    amounts.forEach(item => {
      item.classList.remove('is-selected');
      item.setAttribute('aria-pressed', 'false');
    });
    if (!custom.value) {
      custom.removeAttribute('aria-invalid');
      setAmount(1000);
      setStatus('');
      return;
    }
    const value = Number(custom.value);
    if (!Number.isFinite(value) || value < 1 || value > 1000) {
      custom.setAttribute('aria-invalid', 'true');
      setStatus('Enter an amount from $1 to $1,000 CAD.');
      return;
    }
    custom.removeAttribute('aria-invalid');
    setAmount(Math.round(value * 100));
    setStatus('');
  });

  function stripeScript() {
    if (window.Stripe) return Promise.resolve();
    if (window.stripeScriptPromise) return window.stripeScriptPromise;
    window.stripeScriptPromise = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://js.stripe.com/v3/';
      script.async = true;
      script.onload = resolve;
      script.onerror = () => {
        window.stripeScriptPromise = null;
        reject(new Error('Could not load Stripe. Try the hosted checkout link instead.'));
      };
      document.head.append(script);
    });
    return window.stripeScriptPromise;
  }

  start.addEventListener('click', async () => {
    if (custom.value && custom.getAttribute('aria-invalid') === 'true') return;
    start.disabled = true;
    setStatus('Connecting securely to Stripe…');
    try {
      const response = await fetch('/api/create-support-intent', {
        method: 'POST',
        headers: {'content-type': 'application/json'},
        body: JSON.stringify({amount}),
        credentials: 'same-origin',
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not start secure checkout.');
      await stripeScript();
      stripe = window.Stripe(result.publishableKey);
      elements = stripe.elements({clientSecret: result.clientSecret, appearance: {theme: 'stripe'}});
      elements.create('payment').mount('#support-payment-element');
      form.hidden = false;
      start.hidden = true;
      amounts.forEach(button => { button.disabled = true; });
      custom.disabled = true;
      setStatus(`Payment details for $${dollars(amount)} CAD are collected securely by Stripe. DrawSight does not receive or store your card details.`);
    } catch (error) {
      setStatus(error.message || 'Could not start checkout. Use the Stripe-hosted checkout link below.');
      start.disabled = false;
    }
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (!stripe || !elements) return;
    pay.disabled = true;
    setStatus('Submitting payment securely…');
    try {
      const result = await stripe.confirmPayment({
        elements,
        confirmParams: {return_url: `${location.origin}/support/thanks.html`},
        redirect: 'if_required',
      });
      if (result.error) throw new Error(result.error.message || 'Payment was not completed.');
      if (result.paymentIntent?.status === 'succeeded') {
        form.innerHTML = '<h3>Thank you for supporting DrawSight.</h3><p>Your payment was confirmed by Stripe.</p>';
        setStatus('');
      } else if (result.paymentIntent?.status === 'processing') {
        pay.disabled = true;
        setStatus('Your payment is processing. Check with Stripe for the latest status.');
      } else {
        throw new Error('Payment could not be confirmed. Please try again or use hosted checkout.');
      }
    } catch (error) {
      setStatus(error.message || 'Payment could not be completed.');
      pay.disabled = false;
    }
  });
})();
