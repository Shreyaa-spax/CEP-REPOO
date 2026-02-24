// Main JavaScript file for SSO NGO Platform

document.addEventListener('DOMContentLoaded', function () {
    // Code to run on page load
    console.log("SSO NGO Platform Initialized.");

    // Dismiss alerts automatically after 5 seconds
    setTimeout(function () {
        let alerts = document.querySelectorAll('.alert');
        alerts.forEach(function (alert) {
            let bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);
});
