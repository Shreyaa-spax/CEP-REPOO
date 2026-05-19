document.addEventListener("DOMContentLoaded", function () {

    const textarea = document.querySelector("textarea[name='reason']");
    if (!textarea) return;

    function autoResize() {
        textarea.style.height = "auto";
        textarea.style.height = textarea.scrollHeight + "px";
    }

    textarea.addEventListener("input", autoResize);

    autoResize();
});