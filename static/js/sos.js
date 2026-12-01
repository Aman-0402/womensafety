// SOS: get the location, put it into the message links, then save it.
(function () {
    const button = document.getElementById("sosButton");
    const status = document.getElementById("sosStatus");
    const dialog = document.getElementById("sosDialog");
    const mapRow = document.getElementById("sosMap");
    const token = document.querySelector('meta[name="csrf-token"]').content;

    function say(text, state) {
        status.textContent = text;
        status.dataset.state = state || "";
    }

    function setMessages(mapUrl) {
        const text = encodeURIComponent(
            mapUrl ? "I need help. My location: " + mapUrl : "I need help. Please call me."
        );
        document.querySelectorAll("[data-sms]").forEach(function (link) {
            link.href = "sms:" + link.dataset.sms + "?body=" + text;
        });
        document.querySelectorAll("[data-whatsapp]").forEach(function (link) {
            link.href = "https://wa.me/" + link.dataset.whatsapp + "?text=" + text;
        });
    }

    async function save(coords) {
        const mapUrl = "https://www.google.com/maps?q=" + coords.latitude + "," + coords.longitude;
        // Update the message links first so they work even if saving fails.
        setMessages(mapUrl);
        mapRow.querySelector("a").href = mapUrl;
        mapRow.hidden = false;
        say("Saving your location...", "busy");

        const controller = new AbortController();
        const timer = setTimeout(function () { controller.abort(); }, 10000);
        try {
            const response = await fetch("/send-sos", {
                method: "POST",
                headers: { "Content-Type": "application/json", "X-CSRFToken": token },
                signal: controller.signal,
                body: JSON.stringify({
                    latitude: coords.latitude,
                    longitude: coords.longitude,
                    accuracy: coords.accuracy
                })
            });
            const result = await response.json();
            if (result.success) {
                say(result.message, "done");
            } else {
                say(result.message + " Call 112, or use Text or WhatsApp to send your location.", "failed");
            }
        } catch (error) {
            say("Couldn't save the alert. Call 112, or use Text or WhatsApp to send your location.", "failed");
        } finally {
            clearTimeout(timer);
            button.disabled = false;
        }
    }

    function start() {
        if (!navigator.geolocation) {
            say("This browser can't find your location. Call 112 or a contact.", "failed");
            return;
        }
        button.disabled = true;
        say("Finding your location...", "busy");
        navigator.geolocation.getCurrentPosition(
            function (position) { save(position.coords); },
            function () {
                say("Location is blocked or unavailable. Call 112 or a contact.", "failed");
                button.disabled = false;
            },
            { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
        );
    }

    setMessages();

    button.addEventListener("click", function () {
        if (typeof dialog.showModal !== "function") {
            start();
            return;
        }
        dialog.returnValue = "";
        dialog.showModal();
    });

    dialog.addEventListener("close", function () {
        if (dialog.returnValue === "yes") {
            start();
        }
    });
})();
