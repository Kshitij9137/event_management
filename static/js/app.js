(function () {
    document.addEventListener("submit", function (event) {
        if (event.defaultPrevented) return;
        event.target.querySelectorAll("button:not([type=button])").forEach(function (button) {
            button.dataset.label = button.textContent;
            button.disabled = true;
            button.textContent = "Please wait...";
        });
    });

    window.addEventListener("pageshow", function () {
        document.querySelectorAll("button[data-label]").forEach(function (button) {
            button.disabled = false;
            button.textContent = button.dataset.label;
        });
    });
})();
