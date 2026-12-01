// Scroll reveals and 3D tilt. Pages work the same without this file.
(function () {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    // Reveal blocks as they scroll into view. Only blocks below the fold start hidden.
    if ("IntersectionObserver" in window) {
        const observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.remove("waiting");
                    observer.unobserve(entry.target);
                }
            });
        }, { rootMargin: "0px 0px -8% 0px" });
        const swiping = window.matchMedia("(max-width: 860px)").matches;
        document.querySelectorAll("[data-reveal]").forEach(function (element) {
            // On phones the steps are a swipe row, so they stay visible.
            if (swiping && element.closest(".steps")) return;
            if (element.getBoundingClientRect().top > window.innerHeight * 0.9) {
                element.classList.add("waiting");
                observer.observe(element);
            }
        });
    }

    // Tilt toward the mouse. Skipped on touch screens.
    if (!window.matchMedia("(hover: hover) and (pointer: fine)").matches) return;
    document.querySelectorAll("[data-tilt]").forEach(function (element) {
        element.addEventListener("pointermove", function (event) {
            const box = element.getBoundingClientRect();
            const x = (event.clientX - box.left) / box.width - 0.5;
            const y = (event.clientY - box.top) / box.height - 0.5;
            element.style.setProperty("--turn", (x * 12).toFixed(2) + "deg");
            element.style.setProperty("--lean", (-y * 12).toFixed(2) + "deg");
        });
        element.addEventListener("pointerleave", function () {
            element.style.removeProperty("--turn");
            element.style.removeProperty("--lean");
        });
    });
})();
