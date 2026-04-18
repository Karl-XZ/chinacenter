(function () {
  function ready(fn) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn, { once: true });
    } else {
      fn();
    }
  }

  function contactEnhancer() {
    var form = document.querySelector(".wpr-form");
    if (!form || form.dataset.mirrorBound === "1") {
      return;
    }

    form.dataset.mirrorBound = "1";

    var submitWrap = form.querySelector(".wpr-form-field-type-submit") || form;
    var button = form.querySelector('button[type="submit"]');
    var loader = form.querySelector(".wpr-double-bounce");
    var emailField = form.querySelector('[name="form_fields[email]"]');
    var nameField = form.querySelector('[name="form_fields[name]"]');
    var messageField = form.querySelector('[name="form_fields[message]"]');

    var status = document.createElement("div");
    status.className = "mirror-form-status";
    status.setAttribute("aria-live", "polite");
    submitWrap.appendChild(status);

    function setBusy(isBusy) {
      if (button) {
        button.disabled = isBusy;
      }
      if (loader) {
        loader.classList.toggle("wpr-loader-hidden", !isBusy);
      }
    }

    function showStatus(kind, html) {
      status.className = "mirror-form-status " + kind;
      status.innerHTML = html;
    }

    form.addEventListener(
      "submit",
      async function (event) {
        event.preventDefault();
        event.stopImmediatePropagation();

        if (typeof form.reportValidity === "function" && !form.reportValidity()) {
          return;
        }

        var email = emailField ? emailField.value.trim() : "";
        var name = nameField ? nameField.value.trim() : "";
        var message = messageField ? messageField.value.trim() : "";

        if (!email) {
          showStatus("is-error", "Bitte geben Sie eine E-Mail-Adresse an.");
          return;
        }

        if (!message) {
          showStatus("is-error", "Bitte geben Sie eine Nachricht ein.");
          return;
        }

        setBusy(true);
        showStatus("", "");

        try {
          var response = await fetch("/api/contact", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Accept: "application/json",
            },
            body: JSON.stringify({
              name: name,
              email: email,
              message: message,
              page: document.title,
              page_url: window.location.href,
            }),
          });

          var payload = {};
          try {
            payload = await response.json();
          } catch (error) {
            payload = {};
          }

          if (!response.ok) {
            throw new Error(payload.error || "Die Nachricht konnte nicht gesendet werden.");
          }

          form.reset();
          showStatus("is-success", "Danke. Ihre Nachricht wurde erfolgreich gesendet.");
        } catch (error) {
          showStatus(
            "is-error",
            'Senden derzeit nicht verf\u00fcgbar. Bitte schreiben Sie direkt an <a href="mailto:info@chinacenter.at">info@chinacenter.at</a>.'
          );
        } finally {
          setBusy(false);
        }
      },
      true
    );
  }

  ready(contactEnhancer);
})();
