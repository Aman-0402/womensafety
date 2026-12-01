// Mobile Navigation Menu
const menuBtn = document.getElementById("menuBtn");
const navLinks = document.getElementById("navLinks");

menuBtn.addEventListener("click", function () {
    navLinks.classList.toggle("active");
});

// Close menu after clicking a link
document.querySelectorAll(".nav-links a").forEach(function(link) {
    link.addEventListener("click", function() {
        navLinks.classList.remove("active");
    });
});

// SOS Demo Button
const sosBtn = document.getElementById("sosBtn");

sosBtn.addEventListener("click", function () {
    alert(
        "This is a demo SOS feature. No emergency alert has been sent."
    );
});