(function () {
    const rows = document.getElementById("formset-rows");
    const addButton = document.getElementById("add-row");
    const template = document.getElementById("empty-form-template");
    const total = document.querySelector("input[name$='TOTAL_FORMS']");
    if (!rows || !addButton || !template || !total) return;

    addButton.addEventListener("click", function () {
        const index = parseInt(total.value, 10);
        rows.insertAdjacentHTML(
            "beforeend",
            template.innerHTML.replace(/__prefix__/g, index)
        );
        total.value = index + 1;
    });
})();
