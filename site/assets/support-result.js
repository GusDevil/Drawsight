(async function () {
  'use strict';
  const message = document.querySelector('#support-result');
  const params = new URLSearchParams(location.search);
  const clientSecret = params.get('payment_intent_client_secret');
  if (!clientSecret || !/^pi_[A-Za-z0-9]+_secret_[A-Za-z0-9]+$/.test(clientSecret)) {
    message.textContent = 'No payment confirmation was found. If you completed a payment, check your Stripe receipt.';
    return;
  }
  try {
    const configResponse = await fetch('/api/support-config', {credentials: 'same-origin'});
    const config = await configResponse.json();
    if (!configResponse.ok || !config.publishableKey?.startsWith('pk_test_')) {
      throw new Error('Payment confirmation is temporarily unavailable.');
    }
    await new Promise((resolve, reject) => {
      if (window.Stripe) return resolve();
      const script = document.createElement('script');
      script.src = 'https://js.stripe.com/v3/';
      script.async = true;
      script.onload = resolve;
      script.onerror = () => reject(new Error('Could not load Stripe to verify the payment.'));
      document.head.append(script);
    });
    const stripe = window.Stripe(config.publishableKey);
    const result = await stripe.retrievePaymentIntent(clientSecret);
    if (result.paymentIntent?.status === 'succeeded') {
      message.textContent = 'Thank you for supporting DrawSight. Stripe confirmed your payment.';
    } else if (result.paymentIntent?.status === 'processing') {
      message.textContent = 'Your payment is processing. Check with Stripe for the latest status.';
    } else {
      message.textContent = 'Payment was not completed. You can try again from the homepage.';
    }
  } catch (error) {
    message.textContent = error.message || 'We could not confirm the payment. Check your Stripe receipt or contact us.';
  }
})();
