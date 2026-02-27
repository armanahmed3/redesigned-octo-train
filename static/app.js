document.addEventListener('DOMContentLoaded', () => {
    // Nav Navigation
    const navLinks = document.querySelectorAll('.sidebar a');
    const panels = document.querySelectorAll('.panel');

    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const targetId = link.getAttribute('data-target');

            navLinks.forEach(l => l.classList.remove('active'));
            link.classList.add('active');

            panels.forEach(p => p.classList.remove('active'));
            document.getElementById(targetId).classList.add('active');
        });
    });

    // File Upload Handling
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });

    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        if (e.dataTransfer.files.length) {
            fileInput.files = e.dataTransfer.files;
            handleFileUpload(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length) {
            handleFileUpload(e.target.files[0]);
        }
    });

    function handleFileUpload(file) {
        const formData = new FormData();
        formData.append('file', file);

        dropZone.querySelector('h3').innerText = "Uploading & Cleaning...";

        fetch('/api/upload', {
            method: 'POST',
            body: formData
        })
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    alert(data.error);
                    dropZone.querySelector('h3').innerText = "Click to Upload or Drag & Drop";
                    return;
                }

                const results = document.getElementById('upload-results');
                results.style.display = 'block';
                results.innerHTML = `
                <p>Upload Success!</p>
                <p>Total Emails: <span>${data.total_uploaded}</span></p>
                <p>Cleaned/Valid Mails: <span>${data.cleaned_count}</span></p>
                <p style="color:var(--danger)">Invalid Removed: ${data.invalid_removed}</p>
                <p style="color:var(--danger)">Duplicates Removed: ${data.duplicates_removed}</p>
                <p>List ID: ${data.list_id}</p>
            `;
                dropZone.querySelector('h3').innerText = "Click to Upload or Drag & Drop";
                fetchState();
            })
            .catch(error => {
                console.error(error);
                alert("Error uploading file.");
                dropZone.querySelector('h3').innerText = "Click to Upload or Drag & Drop";
            });
    }

    // SMTP Form
    const smtpForm = document.getElementById('smtp-form');
    smtpForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const data = {
            host: document.getElementById('smtp-host').value,
            port: document.getElementById('smtp-port').value,
            user: document.getElementById('smtp-user').value,
            pass: document.getElementById('smtp-pass').value,
            from_email: document.getElementById('smtp-from-email').value,
            from_name: document.getElementById('smtp-from-name').value
        };

        fetch('/api/smtp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        }).then(res => res.json()).then(data => {
            smtpForm.reset();
            fetchState();
        });
    });

    // Template Form
    const tplForm = document.getElementById('template-form');
    tplForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const data = {
            name: document.getElementById('tpl-name').value,
            subject: document.getElementById('tpl-subject').value,
            body: document.getElementById('tpl-body').value
        };

        fetch('/api/templates', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        }).then(res => res.json()).then(data => {
            tplForm.reset();
            fetchState();
        });
    });

    // Campaign Form
    const campForm = document.getElementById('campaign-form');
    campForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const smtpSelect = document.getElementById('camp-smtps');
        const selectedSmtps = Array.from(smtpSelect.selectedOptions).map(opt => opt.value);

        const data = {
            name: document.getElementById('camp-name').value,
            list_id: document.getElementById('camp-list').value,
            template_id: document.getElementById('camp-template').value,
            smtp_ids: selectedSmtps,
            schedule_time: document.getElementById('camp-time').value || null
        };

        fetch('/api/campaigns', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        }).then(res => res.json()).then(data => {
            campForm.reset();
            alert("Campaign created!");
            fetchState();
        });
    });

    // Fetch and populate State
    function fetchState() {
        fetch('/api/state')
            .then(res => res.json())
            .then(data => {
                // Stats
                document.getElementById('stat-campaigns').innerText = data.campaigns.length;
                document.getElementById('stat-leads').innerText = data.leads_lists.length;
                document.getElementById('stat-smtp').innerText = data.smtps.length;
                document.getElementById('stat-templates').innerText = data.templates.length;

                // Leads List
                const listTbody = document.querySelector('#lists-table tbody');
                const campListSel = document.getElementById('camp-list');
                listTbody.innerHTML = '';
                campListSel.innerHTML = '';
                data.leads_lists.forEach(l => {
                    listTbody.innerHTML += `<tr><td>${l.id}</td><td><span class="badge badge-success">${l.count}</span></td></tr>`;
                    campListSel.innerHTML += `<option value="${l.id}">${l.id} (${l.count} users)</option>`;
                });

                // Templates Table & Select
                const tplTbody = document.querySelector('#templates-table tbody');
                const campTplSel = document.getElementById('camp-template');
                tplTbody.innerHTML = '';
                campTplSel.innerHTML = '';
                data.templates.forEach(t => {
                    tplTbody.innerHTML += `<tr>
                    <td>${t.name}</td>
                    <td>${t.subject}</td>
                    <td><button class="btn btn-danger btn-sm" onclick="deleteTemplate('${t.id}')">Delete</button></td>
                </tr>`;
                    campTplSel.innerHTML += `<option value="${t.id}">${t.name}</option>`;
                });

                // SMTP Table & Select
                const smtpTbody = document.querySelector('#smtp-table tbody');
                const campSmtpSel = document.getElementById('camp-smtps');
                smtpTbody.innerHTML = '';
                campSmtpSel.innerHTML = '';
                data.smtps.forEach(s => {
                    smtpTbody.innerHTML += `<tr>
                    <td>${s.host}</td>
                    <td>${s.user}</td>
                    <td>${s.from_email}</td>
                    <td><button class="btn btn-danger btn-sm" onclick="deleteSmtp('${s.id}')">Delete</button></td>
                </tr>`;
                    campSmtpSel.innerHTML += `<option value="${s.id}">${s.user} (${s.host})</option>`;
                });

                // Campaigns Table
                const campTbody = document.querySelector('#campaigns-table tbody');
                campTbody.innerHTML = '';
                // sort recent first
                const sortedCamps = [...data.campaigns].reverse();
                sortedCamps.forEach(c => {
                    let badgeClass = 'badge-success';
                    if (c.status === 'Starting' || c.status === 'Running') badgeClass = 'badge-warning';
                    if (c.status.includes('Scheduled')) badgeClass = 'badge-warning';

                    campTbody.innerHTML += `<tr>
                    <td>${c.name}</td>
                    <td><span class="badge ${badgeClass}">${c.status}</span></td>
                    <td>${c.sent} sent / <span style="color:var(--danger)">${c.failed} failed</span></td>
                    <td>${c.total}</td>
                </tr>`;
                });
            });
    }

    // Expose deletes
    window.deleteTemplate = function (id) {
        if (!confirm("Are you sure?")) return;
        fetch('/api/templates/' + id, { method: 'DELETE' }).then(() => fetchState());
    }

    window.deleteSmtp = function (id) {
        if (!confirm("Are you sure?")) return;
        fetch('/api/smtp/' + id, { method: 'DELETE' }).then(() => fetchState());
    }

    // Initial Fetch
    fetchState();

    // Poll for status update
    setInterval(fetchState, 5000);
});
