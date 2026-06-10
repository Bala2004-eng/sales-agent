/**
 * google_apps_script/form_webhook.gs
 * ─────────────────────────────────────
 * Google Apps Script to send Google Form submissions to the Sales Agent webhook.
 *
 * HOW TO USE:
 * 1. Open your Google Form
 * 2. Click ⋮ (3 dots) → Script Editor
 * 3. Paste this entire script
 * 4. Replace APP_WEBHOOK_URL with your deployed app URL
 * 5. Click Save
 * 6. Triggers → Add Trigger → onFormSubmit → On form submit
 * 7. Grant permissions when prompted
 *
 * IMPORTANT: Match the array indices (e.values[N]) to your form question ORDER.
 * The first element (e.values[0]) is always the timestamp.
 */

// ── Configuration ────────────────────────────────────────────────
var APP_WEBHOOK_URL = "https://your-app.railway.app/webhook/google-form";

/**
 * Main trigger function — called automatically on every form submission.
 * @param {Object} e - The form submit event object
 */
function onFormSubmit(e) {
  try {
    // e.values is a 0-indexed array of form response values
    // e.values[0] is always the submission timestamp
    // Adjust indices to match your Google Form field ORDER
    var data = {
      "first_name":  e.values[1] || "",
      "last_name":   e.values[2] || "",
      "email":       e.values[3] || "",
      "company":     e.values[4] || "",
      "role":        e.values[5] || "",
      "team_size":   parseInt(e.values[6]) || null,
      "pain_point":  e.values[7] || "",
      "budget":      e.values[8] || "",
      "timeline":    e.values[9] || "",
      "source":      "google_form",
      "google_form_id": e.response.getId()
    };

    // Validate required fields before sending
    if (!data.email || !data.first_name || !data.company) {
      Logger.log("Missing required fields — skipping webhook call");
      return;
    }

    // Send to Sales Agent webhook
    var options = {
      "method": "post",
      "contentType": "application/json",
      "payload": JSON.stringify(data),
      "muteHttpExceptions": true,
      "followRedirects": true
    };

    var response = UrlFetchApp.fetch(APP_WEBHOOK_URL, options);
    var responseCode = response.getResponseCode();
    var responseBody = response.getContentText();

    if (responseCode === 202) {
      Logger.log("✅ Lead submitted successfully: " + data.email);
      Logger.log("Response: " + responseBody);
    } else {
      Logger.log("⚠️ Unexpected response code: " + responseCode);
      Logger.log("Body: " + responseBody);
    }

  } catch (error) {
    Logger.log("❌ Error sending to webhook: " + error.toString());
  }
}

/**
 * Test function — run this manually in Apps Script editor to verify setup.
 * Click Run → testWebhook to test without a real form submission.
 */
function testWebhook() {
  var testData = {
    "first_name": "Test",
    "last_name": "Lead",
    "email": "test@example.com",
    "company": "Test Company",
    "role": "Manager",
    "team_size": 25,
    "pain_point": "Testing the webhook integration",
    "budget": "$1,000/month",
    "timeline": "1 month",
    "source": "google_form"
  };

  var options = {
    "method": "post",
    "contentType": "application/json",
    "payload": JSON.stringify(testData),
    "muteHttpExceptions": true
  };

  var response = UrlFetchApp.fetch(APP_WEBHOOK_URL, options);
  Logger.log("Test response: " + response.getResponseCode());
  Logger.log("Body: " + response.getContentText());
}
