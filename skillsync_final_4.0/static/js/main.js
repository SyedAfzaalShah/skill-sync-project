// SkillSync — Main JS

document.addEventListener('DOMContentLoaded', function () {

    // ── Sidebar toggle ──────────────────────────────────────────
    const sidebar = document.getElementById('sidebar');
    const content = document.querySelector('.ss-content');
    const toggleBtn = document.getElementById('sidebarToggle');

    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener('click', function () {
            if (window.innerWidth <= 768) {
                sidebar.classList.toggle('show');
            } else {
                sidebar.classList.toggle('collapsed');
                content && content.classList.toggle('expanded');
            }
        });
    }

    // ── Auto-dismiss alerts after 5 seconds ────────────────────
    document.querySelectorAll('.ss-alert').forEach(function (alert) {
        setTimeout(function () {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            bsAlert && bsAlert.close();
        }, 5000);
    });

    // ── Confirm delete actions ──────────────────────────────────
    document.querySelectorAll('[data-confirm]').forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            const msg = this.dataset.confirm || 'Are you sure?';
            if (!confirm(msg)) {
                e.preventDefault();
                e.stopPropagation();
            }
        });
    });

    // ── Star rating widget ──────────────────────────────────────
    document.querySelectorAll('.star-rating input').forEach(function (radio) {
        radio.addEventListener('change', function () {
            // Visual feedback already handled by CSS
        });
    });

    // ── Character counter for textareas ────────────────────────
    document.querySelectorAll('textarea[maxlength]').forEach(function (ta) {
        const max = parseInt(ta.getAttribute('maxlength'));
        const counter = document.createElement('small');
        counter.className = 'text-muted d-block text-end mt-1';
        counter.textContent = '0 / ' + max;
        ta.parentNode.insertBefore(counter, ta.nextSibling);
        ta.addEventListener('input', function () {
            counter.textContent = this.value.length + ' / ' + max;
            if (this.value.length > max * 0.9) counter.className = 'text-warning d-block text-end mt-1';
            else counter.className = 'text-muted d-block text-end mt-1';
        });
        // Init
        counter.textContent = ta.value.length + ' / ' + max;
    });

    // ── Profile picture preview ─────────────────────────────────
    const picInput = document.getElementById('profile_picture');
    const picPreview = document.getElementById('pic_preview');
    if (picInput && picPreview) {
        picInput.addEventListener('change', function () {
            const file = this.files[0];
            if (file) {
                const reader = new FileReader();
                reader.onload = function (e) {
                    picPreview.src = e.target.result;
                    picPreview.style.display = 'block';
                };
                reader.readAsDataURL(file);
            }
        });
    }

    // ── Session notes auto-save indicator ──────────────────────
    const notesForm = document.getElementById('notesForm');
    if (notesForm) {
        const saved = document.createElement('span');
        saved.className = 'text-success ms-2 small';
        saved.style.display = 'none';
        saved.textContent = '✓ Saved';
        notesForm.querySelector('button') && notesForm.querySelector('button').parentNode.appendChild(saved);
    }

    // ── Skill request modal pre-fill ───────────────────────────
    const requestBtns = document.querySelectorAll('[data-skill-id]');
    requestBtns.forEach(function (btn) {
        btn.addEventListener('click', function () {
            const skillId = this.dataset.skillId;
            const skillName = this.dataset.skillName;
            const modalSkillInput = document.getElementById('modal_skill_id');
            const modalSkillName = document.getElementById('modal_skill_name');
            if (modalSkillInput) modalSkillInput.value = skillId;
            if (modalSkillName) modalSkillName.textContent = skillName;
        });
    });
});