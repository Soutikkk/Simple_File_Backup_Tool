document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    fetchStats();
    fetchRecentLogs();
    
    // Form submissions
    document.getElementById('manual-backup-form').addEventListener('submit', handleManualBackup);
    document.getElementById('schedule-backup-form').addEventListener('submit', handleScheduleBackup);
    document.getElementById('restore-backup-form').addEventListener('submit', handleRestoreBackup);
});

// Tab Navigation
function initTabs() {
    const navItems = document.querySelectorAll('.nav-item');
    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const targetId = item.getAttribute('data-tab');
            
            // Update nav active state
            navItems.forEach(nav => nav.classList.remove('active'));
            item.classList.add('active');
            
            // Update title
            document.getElementById('page-title').textContent = item.querySelector('span').textContent;
            
            // Show target section
            document.querySelectorAll('.tab-content').forEach(tab => tab.classList.remove('active'));
            document.getElementById(targetId).classList.add('active');
            
            // Load specific data based on tab
            if (targetId === 'dashboard') {
                fetchStats();
                fetchRecentLogs();
            } else if (targetId === 'schedule') {
                fetchSchedules();
            } else if (targetId === 'restore') {
                fetchBackups();
            } else if (targetId === 'logs') {
                fetchLogs();
            }
        });
    });
}

// Format Date
function formatDate(isoString) {
    const date = new Date(isoString);
    return date.toLocaleString();
}

// API Calls
async function fetchStats() {
    try {
        const res = await fetch('/api/stats');
        const data = await res.json();
        
        document.getElementById('stat-total-backups').textContent = data.total_backups;
        document.getElementById('stat-total-size').textContent = data.total_size_mb + ' MB';
        document.getElementById('stat-active-jobs').textContent = data.active_jobs;
    } catch (error) {
        console.error('Error fetching stats:', error);
    }
}

async function fetchRecentLogs() {
    try {
        const res = await fetch('/api/logs');
        const logs = await res.json();
        const tbody = document.getElementById('recent-logs-table');
        tbody.innerHTML = '';
        
        // Show up to 5 recent logs
        logs.slice(0, 5).forEach(log => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><span class="status-badge status-${log.status}">${log.status}</span></td>
                <td>${log.message}</td>
                <td style="color: var(--text-muted); font-size: 0.8rem;">${formatDate(log.timestamp)}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (error) {
        console.error('Error fetching logs:', error);
    }
}

async function fetchLogs() {
    try {
        const res = await fetch('/api/logs');
        const logs = await res.json();
        const tbody = document.getElementById('full-logs-table');
        tbody.innerHTML = '';
        
        logs.forEach(log => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><span class="status-badge status-${log.status}">${log.status}</span></td>
                <td style="color: var(--text-muted); font-size: 0.8rem; white-space: nowrap;">${formatDate(log.timestamp)}</td>
                <td>${log.message}</td>
                <td style="color: var(--text-muted); font-size: 0.8rem; word-break: break-all;">${log.source || '-'}</td>
            `;
            tbody.appendChild(tr);
        });
    } catch (error) {
        console.error('Error fetching full logs:', error);
    }
}

async function fetchSchedules() {
    try {
        const res = await fetch('/api/jobs');
        const jobs = await res.json();
        const tbody = document.getElementById('schedules-table');
        tbody.innerHTML = '';
        
        if(jobs.length === 0) {
            tbody.innerHTML = '<tr><td colspan="3" style="text-align:center;">No active schedules</td></tr>';
            return;
        }

        jobs.forEach(job => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td style="word-break: break-all;">${job.source_path}</td>
                <td>Every ${job.interval_value} ${job.interval_type}</td>
                <td>
                    <button class="btn btn-sm btn-danger" onclick="deleteSchedule('${job.id}')">
                        <i class="fa-solid fa-trash"></i> Delete
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (error) {
        console.error('Error fetching jobs:', error);
    }
}

async function fetchBackups() {
    try {
        const res = await fetch('/api/backups');
        const backups = await res.json();
        const tbody = document.getElementById('backups-table');
        tbody.innerHTML = '';
        
        if(backups.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;">No backups available</td></tr>';
            return;
        }

        backups.forEach(backup => {
            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td>${backup.filename}</td>
                <td>${backup.size_mb} MB</td>
                <td style="color: var(--text-muted); font-size: 0.8rem;">${formatDate(backup.created_at)}</td>
                <td>
                    <div class="actions">
                        <a href="/api/download/${backup.filename}" class="btn btn-sm btn-primary" title="Download">
                            <i class="fa-solid fa-download"></i>
                        </a>
                        <button class="btn btn-sm btn-warning" onclick="showRestoreForm('${backup.filename}')" title="Restore">
                            <i class="fa-solid fa-rotate-left"></i>
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="deleteBackup('${backup.filename}')" title="Delete">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </div>
                </td>
            `;
            tbody.appendChild(tr);
        });
    } catch (error) {
        console.error('Error fetching backups:', error);
    }
}

// Actions
async function handleManualBackup(e) {
    e.preventDefault();
    const sourcePath = document.getElementById('manual-source-path').value;
    const btn = document.getElementById('btn-manual-backup');
    
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Backing up...';
    
    try {
        const res = await fetch('/api/backup', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ source_path: sourcePath })
        });
        
        const data = await res.json();
        if (res.ok) {
            showToast('Success', data.message, 'success');
            document.getElementById('manual-source-path').value = '';
        } else {
            showToast('Error', data.error, 'error');
        }
    } catch (error) {
        showToast('Error', 'Failed to connect to server', 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-play"></i> Start Backup';
    }
}

async function handleScheduleBackup(e) {
    e.preventDefault();
    const sourcePath = document.getElementById('schedule-source-path').value;
    const intervalValue = document.getElementById('schedule-interval-value').value;
    const intervalType = document.getElementById('schedule-interval-type').value;
    
    try {
        const res = await fetch('/api/schedule', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                source_path: sourcePath,
                interval_value: intervalValue,
                interval_type: intervalType
            })
        });
        
        const data = await res.json();
        if (res.ok) {
            showToast('Success', data.message, 'success');
            document.getElementById('schedule-source-path').value = '';
            fetchSchedules(); // Refresh table
        } else {
            showToast('Error', data.error, 'error');
        }
    } catch (error) {
        showToast('Error', 'Failed to schedule backup', 'error');
    }
}

async function deleteSchedule(jobId) {
    if(!confirm('Are you sure you want to remove this schedule?')) return;
    
    try {
        const res = await fetch(`/api/schedule/${jobId}`, { method: 'DELETE' });
        const data = await res.json();
        
        if (res.ok) {
            showToast('Success', data.message, 'success');
            fetchSchedules();
        } else {
            showToast('Error', data.error || 'Failed to delete', 'error');
        }
    } catch (error) {
        showToast('Error', 'Network error', 'error');
    }
}

async function deleteBackup(filename) {
    if(!confirm(`Are you sure you want to delete ${filename}?`)) return;
    
    try {
        const res = await fetch(`/api/backups/${filename}`, { method: 'DELETE' });
        const data = await res.json();
        
        if (res.ok) {
            showToast('Success', data.message, 'success');
            fetchBackups();
        } else {
            showToast('Error', data.error || 'Failed to delete', 'error');
        }
    } catch (error) {
        showToast('Error', 'Network error', 'error');
    }
}

// Restore Flow
function showRestoreForm(filename) {
    document.getElementById('restore-form-container').style.display = 'block';
    document.getElementById('restore-filename').value = filename;
    document.getElementById('restore-filename-display').textContent = filename;
    document.getElementById('restore-destination-path').focus();
    
    // Scroll to form
    document.getElementById('restore-form-container').scrollIntoView({ behavior: 'smooth' });
}

function hideRestoreForm() {
    document.getElementById('restore-form-container').style.display = 'none';
}

async function handleRestoreBackup(e) {
    e.preventDefault();
    const filename = document.getElementById('restore-filename').value;
    const restorePath = document.getElementById('restore-destination-path').value;
    const btn = e.target.querySelector('button[type="submit"]');
    
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Restoring...';
    
    try {
        const res = await fetch('/api/restore', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                filename: filename,
                restore_path: restorePath
            })
        });
        
        const data = await res.json();
        if (res.ok) {
            showToast('Success', data.message, 'success');
            hideRestoreForm();
            document.getElementById('restore-destination-path').value = '';
        } else {
            showToast('Error', data.error, 'error');
        }
    } catch (error) {
        showToast('Error', 'Failed to restore backup', 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

// Toast System
function showToast(title, message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    let iconClass = 'fa-solid fa-circle-info';
    if (type === 'success') iconClass = 'fa-solid fa-circle-check';
    if (type === 'error') iconClass = 'fa-solid fa-circle-exclamation';
    
    toast.innerHTML = `
        <div class="toast-icon">
            <i class="${iconClass}"></i>
        </div>
        <div class="toast-content">
            <h4>${title}</h4>
            <p>${message}</p>
        </div>
        <button class="toast-close" onclick="this.parentElement.remove()">
            <i class="fa-solid fa-times"></i>
        </button>
    `;
    
    container.appendChild(toast);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if(toast.parentElement) {
            toast.style.animation = 'slideOutRight 0.3s ease forwards';
            setTimeout(() => toast.remove(), 300);
        }
    }, 5000);
}
