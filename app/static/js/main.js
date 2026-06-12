// Избранное
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.btn-favorite').forEach(function (btn) {
        btn.addEventListener('click', function () {
            const tourId = this.dataset.tourId;
            const self = this;

            fetch(`/cabinet/favorites/toggle/${tourId}`, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': document.querySelector(
                        'meta[name="csrf-token"]'
                    ).getAttribute('content')
                }
            })
            .then(r => r.json())
            .then(data => {
                if (data.status === 'added') {
                    self.classList.add('active');
                    self.textContent = '♥';
                } else {
                    self.classList.remove('active');
                    self.textContent = '♡';
                }
            })
            .catch(() => {
                window.location.href = '/login';
            });
        });
    });
});

function togglePassword(fieldId, btn) {
    var input = document.getElementById(fieldId);
    if (!input) return;
    if (input.type === 'password') {
        input.type = 'text';
        btn.textContent = '🔒︎';
    } else {
        input.type = 'password';
        btn.textContent = '👁';
    }
}