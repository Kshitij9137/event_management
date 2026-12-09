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

    document.querySelectorAll("[data-sortable]").forEach(function (container) {
        var dragged = null;
        var form = document.getElementById(container.dataset.sortableForm);
        if (!form) return;

        container.querySelectorAll("[data-sortable-item]").forEach(function (item) {
            item.addEventListener("dragstart", function () {
                dragged = item;
                item.classList.add("opacity-50");
            });
            item.addEventListener("dragend", function () {
                item.classList.remove("opacity-50");
            });
            item.addEventListener("dragover", function (event) {
                event.preventDefault();
            });
            item.addEventListener("drop", function (event) {
                event.preventDefault();
                if (!dragged || dragged === item) return;
                var bounds = item.getBoundingClientRect();
                var after = event.clientY > bounds.top + bounds.height / 2;
                container.insertBefore(dragged, after ? item.nextSibling : item);
                form.querySelector("[name=ordered_ids]").value = Array.from(
                    container.querySelectorAll("[data-sortable-item]")
                ).map(function (node) { return node.dataset.id; }).join(",");
                form.submit();
            });
        });
    });
})();
