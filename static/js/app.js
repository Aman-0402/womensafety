// Shared behaviour for every page.

// Ask before destructive actions.
document.addEventListener("submit", function (event) {
    const question = event.target.dataset.confirm;
    if (question && !window.confirm(question)) {
        event.preventDefault();
    }
});

// Show stored UTC times in the visitor's own time zone.
const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
document.querySelectorAll("time[data-local]").forEach(function (element) {
    const date = new Date(element.dateTime);
    if (!Number.isNaN(date.getTime())) {
        element.textContent = timeFormat.format(date);
    }
});

// Demo button on the public home page.
const demoButton = document.querySelector("[data-demo-sos]");
if (demoButton) {
    demoButton.addEventListener("click", function () {
        document.querySelector("[data-demo-status]").textContent =
            "Demo only: nothing was saved or sent. In an emergency call 112.";
    });
}

// Lets the app install on phones and show an offline screen.
if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(function () {});
}
