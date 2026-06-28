const functions = require('firebase-functions');
const fetch = require('node-fetch');

// Webhook relay: vérifie la signature (optionnelle) et relaie vers le backend Django
exports.webhookHandler = functions.https.onRequest(async (req, res) => {
  try {
    const config = functions.config().payments || {};
    const webhookSecret = config.webhook_secret || '';
    const backendUrl = config.backend_url || '';

    // Vérification simple si secret fourni
    if (webhookSecret) {
      const sig = req.headers['x-webhook-signature'] || req.headers['x-signature'] || '';
      if (!sig || sig !== webhookSecret) {
        console.warn('Webhook signature missing or invalid');
        return res.status(401).send('Invalid signature');
      }
    }

    if (!backendUrl) {
      console.error('Backend URL not configured in functions config');
      return res.status(500).send('Backend not configured');
    }

    // Forward body + headers to backend
    const forwardResp = await fetch(backendUrl, {
      method: 'POST',
      headers: Object.assign({}, req.headers, { host: new URL(backendUrl).host }),
      body: JSON.stringify(req.body),
      redirect: 'follow',
    });

    const text = await forwardResp.text();
    res.status(forwardResp.status).send(text);
  } catch (err) {
    console.error('webhookHandler error', err);
    res.status(500).send('Internal error');
  }
});
