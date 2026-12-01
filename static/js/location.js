(function () {
    const button = document.getElementById("locationButton");
    const status = document.getElementById("locationStatus");
    const coordinates = document.getElementById("coordinates");
    const mapRow = document.getElementById("locationMap");

    button.addEventListener("click", function () {
        if (!navigator.geolocation) {
            status.textContent = "This browser can't find your location.";
            return;
        }
        button.disabled = true;
        status.textContent = "Finding your location...";

        navigator.geolocation.getCurrentPosition(
            function (position) {
                const { latitude, longitude, accuracy } = position.coords;
                coordinates.textContent = latitude.toFixed(6) + ", " + longitude.toFixed(6);
                mapRow.querySelector("a").href =
                    "https://www.google.com/maps?q=" + latitude + "," + longitude;
                mapRow.hidden = false;
                status.textContent = "Found, accurate to about " + Math.round(accuracy) + " m.";
                button.disabled = false;
            },
            function () {
                status.textContent = "Allow location access in your browser, then try again.";
                button.disabled = false;
            },
            { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
        );
    });
})();
