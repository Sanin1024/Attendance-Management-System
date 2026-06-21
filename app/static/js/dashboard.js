const API_PREFIX = '/api/v1';

// Debounce helper (Section 6.2)
function debounce(func, wait) {
    let timeout;
    return function (...args) {
        clearTimeout(timeout);
        timeout = setTimeout(() => func.apply(this, args), wait);
    };
}

// HTML Escaper to prevent XSS
function escapeHTML(str) {
    if (str === null || str === undefined) return '';
    if (typeof str !== 'string') str = String(str);
    return str.replace(/[&<>'"]/g, 
        tag => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            "'": '&#39;',
            '"': '&quot;'
        }[tag] || tag)
    );
}

function clearChildren(node) {
    if (!node) return;
    while (node.firstChild) {
        node.removeChild(node.firstChild);
    }
}

function createElement(tag, options = {}, children = []) {
    const element = document.createElement(tag);
    if (options.className) element.className = options.className;
    if (options.text !== undefined) element.textContent = options.text;
    if (options.htmlFor) element.htmlFor = options.htmlFor;
    if (options.type) element.type = options.type;
    if (options.value !== undefined) element.value = options.value;
    if (options.name) element.name = options.name;
    if (options.href) element.href = options.href;
    if (options.colSpan) element.colSpan = options.colSpan;
    if (options.disabled !== undefined) element.disabled = options.disabled;
    if (options.checked !== undefined) element.checked = options.checked;
    if (options.dataset) {
        Object.entries(options.dataset).forEach(([key, value]) => {
            element.dataset[key] = value;
        });
    }
    if (options.style) {
        Object.assign(element.style, options.style);
    }
    children.forEach(child => {
        element.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
    });
    return element;
}

function appendText(parent, text) {
    parent.appendChild(document.createTextNode(text));
}

function appendEmptyRow(tbody, colSpan, message) {
    const row = createElement('tr');
    row.appendChild(createElement('td', { className: 'text-center', colSpan, text: message }));
    tbody.appendChild(row);
}

function tableCell(text, className = '') {
    return createElement('td', { className, text });
}

function badge(text, className) {
    return createElement('span', { className: `badge ${className}`, text });
}

function codeText(text) {
    return createElement('code', { text });
}

function boldText(text) {
    return createElement('b', { text });
}

// Cookie helper
function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return null;
}

// Global Loader
function toggleLoading(show) {
    const spinner = document.getElementById('loading-spinner');
    if (spinner) {
        if (show) spinner.classList.remove('hidden');
        else spinner.classList.add('hidden');
    }
}

// Toast System
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    let iconClass = 'fa-circle-info';
    if (type === 'success') iconClass = 'fa-circle-check';
    if (type === 'error') iconClass = 'fa-circle-xmark';
    if (type === 'warning') iconClass = 'fa-triangle-exclamation';

    const icon = document.createElement('i');
    icon.className = `fa-solid ${iconClass}`;
    
    const span = document.createElement('span');
    span.textContent = message;
    
    toast.appendChild(icon);
    toast.appendChild(span);

    container.appendChild(toast);
    
    // Auto-remove toast after animations finish (3 seconds)
    setTimeout(() => {
        toast.remove();
    }, 3000);
}

// Custom Confirmation Modal
let confirmResolve = null;
function showConfirm(title, message, isDestructive = false) {
    const modal = document.getElementById('confirm-modal');
    const titleEl = document.getElementById('confirm-title');
    titleEl.innerText = title;
    document.getElementById('confirm-message').innerText = message;
    
    if (isDestructive || title.toLowerCase().includes('delete') || title.toLowerCase().includes('deactivate') || title.toLowerCase().includes('logout')) {
        titleEl.style.color = 'var(--color-danger)';
        document.getElementById('confirm-ok-btn').className = 'btn btn-danger';
    } else {
        titleEl.style.color = 'var(--color-text-primary)';
        document.getElementById('confirm-ok-btn').className = 'btn btn-primary';
    }
    
    modal.classList.remove('hidden');
    
    return new Promise((resolve) => {
        confirmResolve = resolve;
    });
}

// Global numbers counter animation (Section 4.6)
function animateValue(obj, start, end, duration, suffix = '') {
    if (!obj) return;
    let startTimestamp = null;
    const isFloat = end % 1 !== 0;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        let current = progress * (end - start) + start;
        if (isFloat) {
            obj.innerHTML = current.toFixed(1) + suffix;
        } else {
            obj.innerHTML = Math.floor(current) + suffix;
        }
        if (progress < 1) {
            window.requestAnimationFrame(step);
        } else {
            obj.innerHTML = (isFloat ? end.toFixed(1) : end) + suffix;
        }
    };
    window.requestAnimationFrame(step);
}

// Client-side Form Validation (Section 4.4)
function validateInput(input) {
    const val = input.value.trim();
    let isValid = true;
    let errorMsg = '';
    
    // Reset state
    input.classList.remove('is-valid', 'is-invalid');
    const errorEl = input.parentNode.querySelector('.form-error');
    if (errorEl) errorEl.remove();

    if (input.required && !val) {
        isValid = false;
        errorMsg = 'This field is required.';
    } else if (val) {
        if (input.type === 'email') {
            const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
            if (!emailRegex.test(val)) {
                isValid = false;
                errorMsg = 'Please enter a valid email address.';
            }
        } else if (input.id === 'user-password' || input.id === 'reset-password') {
            // Validate password complexity
            if (val.length < 8 || !/\d/.test(val)) {
                isValid = false;
                errorMsg = 'Password must be at least 8 characters and contain both letters and numbers.';
            }
        } else if (input.id === 'student-semester' || input.id === 'sub-sem') {
            const sem = parseInt(val);
            if (isNaN(sem) || sem < 1 || sem > 8) {
                isValid = false;
                errorMsg = 'Semester must be between 1 and 8.';
            }
        }
    }
    
    if (!isValid) {
        input.classList.add('is-invalid');
        const err = document.createElement('div');
        err.className = 'form-error';
        err.innerText = errorMsg;
        input.parentNode.appendChild(err);
    } else {
        if (val) {
            input.classList.add('is-valid');
        }
    }
    return isValid;
}

function setupFormValidation(formId) {
    const form = document.getElementById(formId);
    if (!form) return;
    
    const inputs = form.querySelectorAll('input, select');
    inputs.forEach(input => {
        input.addEventListener('blur', () => validateInput(input));
        input.addEventListener('input', () => {
            if (input.classList.contains('is-invalid')) {
                validateInput(input);
            }
        });
    });
    
    form.addEventListener('submit', (e) => {
        let isFormValid = true;
        inputs.forEach(input => {
            if (!validateInput(input)) {
                isFormValid = false;
            }
        });
        if (!isFormValid) {
            e.preventDefault();
            e.stopPropagation();
            showToast('Please fix the errors before submitting.', 'warning');
        }
    });
}

// Global Confirm Button & Modal dismiss handlers (Section 4.3 & 5.2)
document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('confirm-modal');
    const cancelBtn = document.getElementById('confirm-cancel-btn');
    const okBtn = document.getElementById('confirm-ok-btn');
    
    if (cancelBtn && okBtn && modal) {
        cancelBtn.addEventListener('click', () => {
            modal.classList.add('hidden');
            if (confirmResolve) confirmResolve(false);
        });
        
        okBtn.addEventListener('click', () => {
            modal.classList.add('hidden');
            if (confirmResolve) confirmResolve(true);
        });
    }
    
    // Pressing Escape closes all open modals
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            const modals = document.querySelectorAll('.modal:not(.hidden)');
            modals.forEach(m => {
                m.classList.add('hidden');
                if (m.id === 'confirm-modal' && confirmResolve) {
                    confirmResolve(false);
                }
            });
        }
    });

    // Clicking overlay closes modals
    document.querySelectorAll('.modal').forEach(m => {
        m.addEventListener('click', (e) => {
            if (e.target === m) {
                m.classList.add('hidden');
                if (m.id === 'confirm-modal' && confirmResolve) {
                    confirmResolve(false);
                }
            }
        });
    });
    
    // Live date-time display in header
    const datetimeDisplay = document.getElementById('header-datetime');
    if (datetimeDisplay) {
        const updateTime = () => {
            datetimeDisplay.innerText = new Date().toLocaleString();
        };
        updateTime();
        setInterval(updateTime, 1000);
    }
    
    // Sidebar responsive toggle
    const toggleBtn = document.getElementById('sidebar-toggle');
    const sidebar = document.getElementById('app-sidebar');
    if (toggleBtn && sidebar) {
        toggleBtn.addEventListener('click', () => {
            const open = sidebar.classList.toggle('open');
            toggleBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
    }

    // Bind Logout Button
    const logoutBtn = document.getElementById('logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', async () => {
            const confirm = await showConfirm("Logout Confirmation", "Are you sure you want to log out?");
            if (confirm) {
                try {
                    toggleLoading(true);
                    const response = await apiRequest('/auth/logout', 'POST');
                    if (response.ok) {
                        window.location.href = '/login';
                    }
                } catch (e) {
                    showToast("Logout failed", "error");
                } finally {
                    toggleLoading(false);
                }
            }
        });
    }

    // Initialize Global Layout adjustments based on credentials
    loadUserProfile();
});

// Customized API fetch wrapper incorporating version prefixes & CSRF validations
async function apiRequest(endpoint, method = 'GET', body = null, isMultipart = false) {
    const url = `${API_PREFIX}${endpoint}`;
    const headers = {};
    
    // Inject CSRF token for state-modifying requests
    if (['POST', 'PUT', 'DELETE'].includes(method.toUpperCase())) {
        const csrfToken = getCookie('csrf_token');
        if (csrfToken) {
            headers['X-CSRF-Token'] = csrfToken;
        }
    }
    
    const options = {
        method,
        headers
    };
    
    if (body) {
        if (isMultipart) {
            options.body = body; // let browser set boundary automatically
        } else {
            options.headers['Content-Type'] = 'application/json';
            options.body = JSON.stringify(body);
        }
    }
    
    const response = await fetch(url, options);
    
    // Handle unauthenticated redirects
    if (response.status === 401 && !url.includes('/auth/login')) {
        window.location.href = '/login';
        throw new Error('Unauthorized');
    }
    
    return response;
}

// User Profile Loader for Sidebars
async function loadUserProfile() {
    // Determine user role and load details
    const csrf = getCookie('csrf_token');
    const accessCookie = getCookie('access_token');
    
    const sidebar = document.getElementById('app-sidebar');
    const header = document.getElementById('app-header');
    
    if (window.location.pathname === '/login') {
        if (sidebar) sidebar.style.display = 'none';
        if (header) header.style.display = 'none';
        return; // Skip on login page
    }

    // Try fetching student dashboard or admin stats to determine profile details
    // For simplicity, we decode or read the cookie values, or ask a simple endpoint.
    // Let's create a lightweight user info profile retrieval from role-based endpoints
    try {
        let role = null;
        let name = "College User";
        
        // Try admin dashboard stats
        let res = await apiRequest('/admin/dashboard-stats');
        if (res.ok) {
            role = 'admin';
            name = 'Administrator';
        } else {
            // Try student stats
            res = await apiRequest('/student/dashboard');
            if (res.ok) {
                const data = await res.json();
                role = 'student';
                name = data.student_name;
            } else {
                // Try teacher subjects (implies teacher role)
                res = await apiRequest('/teacher/subjects');
                if (res.ok) {
                    role = 'teacher';
                    name = 'Instructor';
                }
            }
        }
        
        if (role) {
            if (sidebar) sidebar.style.display = 'flex';
            if (header) header.style.display = 'flex';
            
            // Set values
            document.getElementById('sidebar-user-name').innerText = name;
            document.getElementById('sidebar-user-role').innerText = role.toUpperCase();
            document.getElementById('user-avatar-initials').innerText = name.split(' ').map(n => n[0]).join('').substring(0,2).toUpperCase();
            
            // Enable nav sections
            if (role === 'admin') {
                document.getElementById('nav-section-admin').style.display = 'block';
                document.getElementById('link-admin-dash').classList.add('active');
            } else if (role === 'teacher') {
                document.getElementById('nav-section-teacher').style.display = 'block';
                if (window.location.pathname.includes('/teacher/reports')) {
                    document.getElementById('link-teacher-reports').classList.add('active');
                } else {
                    document.getElementById('link-teacher-dash').classList.add('active');
                }
            } else if (role === 'student') {
                document.getElementById('nav-section-student').style.display = 'block';
                document.getElementById('link-student-dash').classList.add('active');
            }
        }
    } catch (e) {
        console.error("Failed to load profile", e);
    }
}

// ==========================================
// ADMIN DASHBOARD & AUDIT LOGS IMPLEMENTATION
// ==========================================
let auditPage = 1;
const auditLimit = 20;

async function initAdminDashboard() {
    try {
        toggleLoading(true);
        // Set Chart.js Defaults first
        Chart.defaults.color = '#94a3b8';
        Chart.defaults.borderColor = '#2e3250';
        Chart.defaults.font.family = 'Inter, sans-serif';
        Chart.defaults.font.size = 12;

        // Load stats
        const res = await apiRequest('/admin/dashboard-stats');
        if (res.ok) {
            const data = await res.json();
            
            // Animate counting up (Section 4.6)
            animateValue(document.getElementById('stat-total-students'), 0, parseInt(data.total_students) || 0, 1500);
            animateValue(document.getElementById('stat-total-teachers'), 0, parseInt(data.total_teachers) || 0, 1500);
            animateValue(document.getElementById('stat-total-subjects'), 0, parseInt(data.total_subjects) || 0, 1500);
            animateValue(document.getElementById('stat-overall-attendance'), 0, parseFloat(data.overall_attendance_percentage) || 0, 1500, '%');
            animateValue(document.getElementById('stat-below-75'), 0, parseInt(data.students_below_75) || 0, 1500);

            // Render overall monthly trend line chart (Section 3.2 & 9.3)
            if (data.monthly_trend) {
                drawOverallTrendChart(data.monthly_trend);
            }

            // Render below_threshold widget
            const thresholdWidget = document.getElementById('below-threshold-widget');
            if (thresholdWidget && data.below_threshold) {
                clearChildren(thresholdWidget);
                Object.entries(data.below_threshold).forEach(([dept, count]) => {
                    const row = createElement('div', {
                        style: {
                            display: 'flex',
                            justifyContent: 'space-between',
                            padding: '8px 12px',
                            borderBottom: '1px solid rgba(255, 255, 255, 0.05)',
                            fontSize: '0.9rem'
                        }
                    });
                    const deptSpan = createElement('span', { text: dept, style: { fontWeight: 'bold' } });
                    const countSpan = createElement('span', {
                        text: `${count} student(s)`,
                        style: { fontWeight: 'bold', color: count > 0 ? '#ef4444' : '#22c55e' }
                    });
                    row.appendChild(deptSpan);
                    row.appendChild(countSpan);
                    thresholdWidget.appendChild(row);
                });
            }
        }
        
        // Load department stats and draw chart
        const deptRes = await apiRequest('/admin/department-stats');
        if (deptRes.ok) {
            const deptData = await deptRes.json();
            drawDeptChart(deptData);
        }
        
        // Load audit logs
        await loadAuditLogs();
        
        // Bind filters
        const actionFilter = document.getElementById('audit-filter-action');
        if (actionFilter) {
            actionFilter.addEventListener('change', () => {
                auditPage = 1;
                loadAuditLogs();
            });
        }
        
        const refreshBtn = document.getElementById('refresh-audit-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', loadAuditLogs);
        }

        // Pagination buttons
        document.getElementById('audit-prev-btn').addEventListener('click', () => {
            if (auditPage > 1) {
                auditPage--;
                loadAuditLogs();
            }
        });
        
        document.getElementById('audit-next-btn').addEventListener('click', () => {
            auditPage++;
            loadAuditLogs();
        });
        
    } catch (e) {
        showToast("Failed to initialize dashboard stats", "error");
    } finally {
        toggleLoading(false);
    }
}

let deptChart = null;
function drawDeptChart(data) {
    const canvas = document.getElementById('dept-stats-chart');
    if (!canvas) return;
    
    if (deptChart) {
        deptChart.destroy();
    }
    
    data.sort((a, b) => a.dept_name.localeCompare(b.dept_name));
    
    const ctx = canvas.getContext('2d');
    const gradient = ctx.createLinearGradient(0, 0, canvas.width, 0);
    gradient.addColorStop(0, '#6c63ff');
    gradient.addColorStop(1, '#3b82f6');
    
    deptChart = new Chart(canvas, {
        type: 'bar',
        data: {
            labels: data.map(d => d.dept_name),
            datasets: [{
                label: 'Average Attendance %',
                data: data.map(d => d.avg_attendance_pct),
                backgroundColor: gradient,
                hoverBackgroundColor: '#7f78ff',
                borderColor: '#6c63ff',
                borderWidth: 1,
                borderRadius: 6
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: value => `${value}%`
                    },
                    grid: {
                        color: '#2e3250'
                    }
                },
                y: {
                    grid: {
                        color: 'transparent'
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    callbacks: {
                        label: (context) => ` ${context.label}: ${context.raw.toFixed(1)}%`
                    }
                }
            }
        }
    });
}

let overallTrendChart = null;
function drawOverallTrendChart(trendData) {
    const canvas = document.getElementById('overall-trend-chart');
    if (!canvas) return;

    if (overallTrendChart) {
        overallTrendChart.destroy();
    }

    const ctx = canvas.getContext('2d');
    const gradient = ctx.createLinearGradient(0, 0, 0, canvas.height);
    gradient.addColorStop(0, 'rgba(108, 99, 255, 0.15)');
    gradient.addColorStop(1, 'rgba(108, 99, 255, 0)');

    overallTrendChart = new Chart(canvas, {
        type: 'line',
        data: {
            labels: trendData.map(m => m.month),
            datasets: [{
                label: 'Overall Average Attendance %',
                data: trendData.map(m => m.avg_pct),
                backgroundColor: gradient,
                borderColor: '#6c63ff',
                borderWidth: 2,
                tension: 0.4,
                fill: true,
                pointBackgroundColor: '#6c63ff',
                pointBorderColor: '#0f1117',
                pointBorderWidth: 2,
                pointRadius: 5,
                pointHoverRadius: 7
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    grid: {
                        color: '#2e3250'
                    }
                },
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: value => `${value}%`
                    },
                    grid: {
                        color: '#2e3250'
                    }
                }
            },
            plugins: {
                legend: {
                    display: false
                },
                tooltip: {
                    callbacks: {
                        label: (context) => ` ${context.label}: ${context.raw.toFixed(1)}%`
                    }
                }
            }
        }
    });
}

async function loadAuditLogs() {
    const actionFilter = document.getElementById('audit-filter-action').value;
    let endpoint = `/admin/audit-logs?page=${auditPage}&limit=${auditLimit}`;
    if (actionFilter) {
        endpoint += `&action=${actionFilter}`;
    }
    
    try {
        const res = await apiRequest(endpoint);
        if (res.ok) {
            const data = await res.json();
            const tbody = document.getElementById('audit-table-body');
            clearChildren(tbody);
            
            if (data.logs.length === 0) {
                appendEmptyRow(tbody, 6, 'No logs found');
            } else {
                data.logs.forEach(log => {
                    const row = document.createElement('tr');
                    
                    const formattedDate = new Date(log.timestamp).toLocaleString();
                    
                    const tdDate = document.createElement('td');
                    tdDate.textContent = formattedDate;
                    
                    const tdUser = document.createElement('td');
                    const bUser = document.createElement('b');
                    bUser.textContent = log.user_name || 'System';
                    const smallUser = document.createElement('small');
                    smallUser.className = 'text-muted';
                    smallUser.textContent = ` (ID: ${log.user_id || 'System'})`;
                    tdUser.appendChild(bUser);
                    tdUser.appendChild(smallUser);
                    
                    const tdAction = document.createElement('td');
                    const spanAction = document.createElement('span');
                    spanAction.className = 'badge badge-admin';
                    spanAction.textContent = log.action || '';
                    tdAction.appendChild(spanAction);
                    
                    const tdTable = document.createElement('td');
                    tdTable.textContent = (log.table_name || 'N/A') + ' ';
                    const smallTable = document.createElement('small');
                    smallTable.className = 'text-muted';
                    smallTable.textContent = `(ID: ${log.record_id || 'N/A'})`;
                    tdTable.appendChild(smallTable);
                    
                    const tdIp = document.createElement('td');
                    const codeIp = document.createElement('code');
                    codeIp.textContent = log.ip_address || 'N/A';
                    tdIp.appendChild(codeIp);
                    
                    const tdDetail = document.createElement('td');
                    tdDetail.textContent = log.detail || '';
                    
                    row.appendChild(tdDate);
                    row.appendChild(tdUser);
                    row.appendChild(tdAction);
                    row.appendChild(tdTable);
                    row.appendChild(tdIp);
                    row.appendChild(tdDetail);
                    
                    tbody.appendChild(row);
                });
            }
            
            // Handle pagination bounds
            document.getElementById('audit-pagination-info').innerText = `Showing page ${data.page} of ${data.total_pages || 1}`;
            document.getElementById('audit-prev-btn').disabled = data.page <= 1;
            document.getElementById('audit-next-btn').disabled = data.page >= data.total_pages;
        }
    } catch (e) {
        showToast("Failed to load audit logs", "error");
    }
}

// ===================================
// ADMIN USERS CRUD IMPLEMENTATION
// ===================================
let userPage = 1;
const userLimit = 20;
let departmentsCache = [];

async function initAdminUsers() {
    // Load departments first
    await loadDepartments();
    
    // Load Users
    await loadUsers();
    
    // Bind search & filters
    const search = document.getElementById('user-search');
    const roleSelect = document.getElementById('user-filter-role');
    
    if (search) {
        search.addEventListener('input', debounce(() => {
            userPage = 1;
            loadUsers();
        }, 300));
    }
    if (roleSelect) {
        roleSelect.addEventListener('change', () => {
            userPage = 1;
            loadUsers();
        });
    }

    // Bind Bulk Import Students (with Drag & Drop + Preview)
    const importBtn = document.getElementById('bulk-import-btn');
    const importModal = document.getElementById('bulk-import-modal');
    const importCloseBtn = document.getElementById('bulk-import-close');
    const importCancelBtn = document.getElementById('bulk-import-cancel');
    const dragDropZone = document.getElementById('csv-drag-drop-zone');
    const dragDropFileInput = document.getElementById('drag-drop-file-input');
    const importConfirmBtn = document.getElementById('bulk-import-confirm-btn');
    const previewSection = document.getElementById('import-preview-section');
    const previewBody = document.getElementById('import-preview-body');
    let activeImportFile = null;

    if (importBtn && importModal) {
        importBtn.addEventListener('click', () => {
            importModal.classList.remove('hidden');
            previewSection.classList.add('hidden');
            clearChildren(previewBody);
            importConfirmBtn.disabled = true;
            activeImportFile = null;
        });
    }

    const closeImportModal = () => {
        if (importModal) importModal.classList.add('hidden');
    };
    if (importCloseBtn) importCloseBtn.addEventListener('click', closeImportModal);
    if (importCancelBtn) importCancelBtn.addEventListener('click', closeImportModal);

    // Click on drag drop zone triggers hidden file input
    if (dragDropZone && dragDropFileInput) {
        dragDropZone.addEventListener('click', (e) => {
            if (!e.target.classList.contains('file-picker-trigger') && e.target !== dragDropZone.querySelector('.file-picker-trigger')) {
                // trigger click
            }
            dragDropFileInput.click();
        });
        const pickerTrigger = dragDropZone.querySelector('.file-picker-trigger');
        if (pickerTrigger) {
            pickerTrigger.addEventListener('click', (e) => {
                e.stopPropagation();
                dragDropFileInput.click();
            });
        }

        // Drag & Drop events
        ['dragenter', 'dragover'].forEach(eventName => {
            dragDropZone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dragDropZone.classList.add('dragover');
            }, false);
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dragDropZone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dragDropZone.classList.remove('dragover');
            }, false);
        });

        dragDropZone.addEventListener('drop', (e) => {
            const dt = e.dataTransfer;
            const files = dt.files;
            if (files.length > 0) {
                handleSelectedCSV(files[0]);
            }
        });

        dragDropFileInput.addEventListener('change', () => {
            if (dragDropFileInput.files.length > 0) {
                handleSelectedCSV(dragDropFileInput.files[0]);
            }
        });
    }

    function handleSelectedCSV(file) {
        if (!file.name.endsWith('.csv')) {
            showToast('Please select a valid CSV file.', 'warning');
            return;
        }
        activeImportFile = file;
        
        // Parse CSV client-side for preview
        const reader = new FileReader();
        reader.onload = (e) => {
            try {
                const text = e.target.result;
                const rows = parseCSV(text);
                clearChildren(previewBody);
                
                if (rows.length === 0) {
                    showToast('The CSV file appears to be empty.', 'warning');
                    previewSection.classList.add('hidden');
                    importConfirmBtn.disabled = true;
                    return;
                }
                
                rows.slice(0, 10).forEach(row => {
                    const tr = document.createElement('tr');
                    tr.appendChild(tableCell(row.roll_number || ''));
                    tr.appendChild(tableCell(row.name || ''));
                    tr.appendChild(tableCell(row.email || ''));
                    tr.appendChild(tableCell(row.department || ''));
                    tr.appendChild(tableCell(row.semester || ''));
                    previewBody.appendChild(tr);
                });
                
                previewSection.classList.remove('hidden');
                importConfirmBtn.disabled = false;
            } catch (err) {
                showToast('Failed to parse CSV file preview.', 'error');
            }
        };
        reader.readAsText(file);
    }

    if (importConfirmBtn) {
        importConfirmBtn.addEventListener('click', async () => {
            if (!activeImportFile) return;
            const formData = new FormData();
            formData.append('file', activeImportFile);
            
            const submitText = importConfirmBtn.innerHTML;
            try {
                importConfirmBtn.disabled = true;
                importConfirmBtn.innerHTML = `<span class="btn-spinner"></span> Importing...`;
                toggleLoading(true);
                
                const res = await apiRequest('/admin/students/bulk-import', 'POST', formData, true);
                if (res.ok) {
                    const data = await res.json();
                    showToast(`Successfully imported ${data.inserted} students!`, 'success');
                    closeImportModal();
                    loadUsers();
                } else {
                    const err = await res.json();
                    if (err.errors && err.errors.length > 0) {
                        const firstErr = err.errors[0];
                        showToast(`Row ${firstErr.row}: ${firstErr.reason}`, 'error');
                    } else {
                        showToast(err.msg || 'Bulk import failed', 'error');
                    }
                }
            } catch (e) {
                showToast('Bulk import failed', 'error');
            } finally {
                importConfirmBtn.disabled = false;
                importConfirmBtn.innerHTML = submitText;
                dragDropFileInput.value = '';
                toggleLoading(false);
            }
        });
    }

    // Basic CSV parser for client-side preview
    function parseCSV(text) {
        const lines = text.split('\n');
        if (lines.length === 0) return [];
        const headers = lines[0].split(',').map(h => h.trim().replace(/^["']|["']$/g, ''));
        const rows = [];
        for (let i = 1; i < lines.length; i++) {
            if (!lines[i].trim()) continue;
            const values = lines[i].split(',').map(v => v.trim().replace(/^["']|["']$/g, ''));
            const row = {};
            headers.forEach((h, index) => {
                row[h] = values[index] || '';
            });
            rows.push(row);
        }
        return rows;
    }
    
    // Bind Add modal buttons
    const addBtn = document.getElementById('add-user-btn');
    const modal = document.getElementById('user-modal');
    const closeBtn = document.getElementById('user-modal-close');
    const cancelBtn = document.getElementById('user-modal-cancel');
    const form = document.getElementById('user-form');
    
    if (addBtn && modal) {
        addBtn.addEventListener('click', () => {
            document.getElementById('user-modal-title').innerText = "Add New User";
            form.reset();
            document.getElementById('edit-user-id').value = '';
            document.getElementById('password-group').style.display = 'flex';
            document.getElementById('user-password').required = true;
            document.getElementById('student-only-fields').style.display = 'none';
            modal.classList.remove('hidden');
        });
    }
    
    const closeModal = () => modal.classList.add('hidden');
    if (closeBtn) closeBtn.addEventListener('click', closeModal);
    if (cancelBtn) cancelBtn.addEventListener('click', closeModal);
    
    // Show student fields conditionally
    const roleEl = document.getElementById('user-role');
    if (roleEl) {
        roleEl.addEventListener('change', () => {
            const studentFields = document.getElementById('student-only-fields');
            if (roleEl.value === 'student') {
                studentFields.style.display = 'block';
                document.getElementById('student-roll').required = true;
                document.getElementById('student-semester').required = true;
            } else {
                studentFields.style.display = 'none';
                document.getElementById('student-roll').required = false;
                document.getElementById('student-semester').required = false;
            }
        });
    }
    
    // Form Submit Handler (Create/Edit)
    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const id = document.getElementById('edit-user-id').value;
            const name = document.getElementById('user-name').value.strip ? document.getElementById('user-name').value.strip() : document.getElementById('user-name').value;
            const email = document.getElementById('user-email').value.strip ? document.getElementById('user-email').value.strip() : document.getElementById('user-email').value;
            const password = document.getElementById('user-password').value;
            const role = document.getElementById('user-role').value;
            const dept_id = document.getElementById('user-dept').value;
            
            const payload = { name, email, role, dept_id: dept_id ? parseInt(dept_id) : null };
            if (password) payload.password = password;
            
            if (role === 'student') {
                payload.roll_number = document.getElementById('student-roll').value.strip ? document.getElementById('student-roll').value.strip() : document.getElementById('student-roll').value;
                payload.semester = parseInt(document.getElementById('student-semester').value);
            }
            
            try {
                toggleLoading(true);
                let res;
                if (id) {
                    res = await apiRequest(`/admin/users/${id}`, 'PUT', payload);
                } else {
                    res = await apiRequest('/admin/users', 'POST', payload);
                }
                
                if (res.ok) {
                    showToast(id ? "User updated successfully" : "User created successfully", "success");
                    closeModal();
                    loadUsers();
                } else {
                    const err = await res.json();
                    showToast(err.msg || "Failed to save user", "error");
                }
            } catch (err) {
                showToast("Failed to communicate with server", "error");
            } finally {
                toggleLoading(false);
            }
        });
    }

    // Pagination bounds
    document.getElementById('user-prev-btn').addEventListener('click', () => {
        if (userPage > 1) {
            userPage--;
            loadUsers();
        }
    });
    document.getElementById('user-next-btn').addEventListener('click', () => {
        userPage++;
        loadUsers();
    });
}

async function loadDepartments() {
    try {
        const res = await apiRequest('/admin/departments');
        if (res.ok) {
            departmentsCache = await res.json();
            const userDeptSelect = document.getElementById('user-dept');
            const subDeptSelect = document.getElementById('sub-dept');
            const subjectFilterDept = document.getElementById('subject-filter-dept');
            
            const fillSelect = (select, defaultText = 'Select Department (Optional)') => {
                if (!select) return;
                clearChildren(select);
                select.appendChild(createElement('option', { value: '', text: defaultText }));
                departmentsCache.forEach(d => {
                    const opt = document.createElement('option');
                    opt.value = d.dept_id;
                    opt.innerText = d.name;
                    select.appendChild(opt);
                });
            };
            
            fillSelect(userDeptSelect);
            fillSelect(subDeptSelect, 'Select Department');
            fillSelect(subjectFilterDept, 'All Departments');
        }
    } catch (e) {
        showToast("Failed to load departments list", "error");
    }
}

async function loadUsers() {
    const search = document.getElementById('user-search').value;
    const role = document.getElementById('user-filter-role').value;
    let endpoint = `/admin/users?page=${userPage}&limit=${userLimit}`;
    
    if (search) endpoint += `&q=${encodeURIComponent(search)}`;
    if (role) endpoint += `&role=${role}`;

    try {
        const res = await apiRequest(endpoint);
        if (res.ok) {
            const data = await res.json();
            const tbody = document.getElementById('users-table-body');
            clearChildren(tbody);
            
            if (data.users.length === 0) {
                appendEmptyRow(tbody, 7, 'No users registered');
            } else {
                data.users.forEach(u => {
                    const row = document.createElement('tr');
                    
                    const roleBadge = u.role === 'admin' ? 'badge-admin' : (u.role === 'teacher' ? 'badge-teacher' : 'badge-student');
                    
                    // Match department name
                    const dept = departmentsCache.find(d => d.dept_id === u.dept_id);
                    const deptName = dept ? dept.name : 'N/A';
                    
                    const tdName = document.createElement('td');
                    const bName = document.createElement('b');
                    bName.textContent = u.name || '';
                    tdName.appendChild(bName);
                    
                    const tdEmail = document.createElement('td');
                    tdEmail.textContent = u.email || '';
                    
                    const tdRole = document.createElement('td');
                    const spanRole = document.createElement('span');
                    spanRole.className = `badge ${roleBadge}`;
                    spanRole.textContent = (u.role || '').toUpperCase();
                    tdRole.appendChild(spanRole);
                    
                    const tdDept = document.createElement('td');
                    tdDept.textContent = deptName;
                    
                    const tdStatus = document.createElement('td');
                    const spanDot = document.createElement('span');
                    spanDot.className = `status-dot ${u.is_active ? 'active' : 'inactive'}`;
                    spanDot.style.width = '8px';
                    spanDot.style.height = '8px';
                    spanDot.style.borderRadius = '50%';
                    spanDot.style.display = 'inline-block';
                    spanDot.style.marginRight = '6px';
                    spanDot.style.backgroundColor = u.is_active ? 'var(--color-success)' : 'var(--color-danger)';
                    if (u.is_active) {
                        spanDot.style.boxShadow = '0 0 8px var(--color-success)';
                    } else {
                        spanDot.style.boxShadow = '0 0 8px var(--color-danger)';
                    }
                    const textStatus = document.createTextNode(u.is_active ? ' Active' : ' Inactive');
                    tdStatus.appendChild(spanDot);
                    tdStatus.appendChild(textStatus);
                    
                    const tdActions = document.createElement('td');
                    
                    const editBtn = document.createElement('button');
                    editBtn.className = 'btn btn-secondary btn-sm edit-user-btn';
                    editBtn.setAttribute('data-id', u.user_id);
                    const editIcon = document.createElement('i');
                    editIcon.className = 'fa-solid fa-pen';
                    editBtn.appendChild(editIcon);
                    editBtn.appendChild(document.createTextNode(' Edit'));
                    
                    const deleteBtn = document.createElement('button');
                    deleteBtn.className = 'btn btn-danger btn-sm delete-user-btn';
                    deleteBtn.setAttribute('data-id', u.user_id);
                    const deleteIcon = document.createElement('i');
                    deleteIcon.className = 'fa-solid fa-user-slash';
                    deleteBtn.appendChild(deleteIcon);
                    deleteBtn.appendChild(document.createTextNode(' Deactivate'));
                    
                    tdActions.appendChild(editBtn);
                    tdActions.appendChild(document.createTextNode(' '));
                    tdActions.appendChild(deleteBtn);
                    
                    row.appendChild(tdName);
                    row.appendChild(tdEmail);
                    row.appendChild(tdRole);
                    row.appendChild(tdDept);
                    row.appendChild(tdStatus);
                    row.appendChild(tdActions);
                    
                    tbody.appendChild(row);
                });
                
                // Bind row operations
                document.querySelectorAll('.edit-user-btn').forEach(btn => {
                    btn.addEventListener('click', () => editUserRow(btn.getAttribute('data-id')));
                });
                
                document.querySelectorAll('.delete-user-btn').forEach(btn => {
                    btn.addEventListener('click', () => deleteUserRow(btn.getAttribute('data-id')));
                });
            }
            
            document.getElementById('user-pagination-info').innerText = `Showing page ${data.page} of ${data.total_pages || 1}`;
            document.getElementById('user-prev-btn').disabled = data.page <= 1;
            document.getElementById('user-next-btn').disabled = data.page >= data.total_pages;
        }
    } catch (e) {
        showToast("Failed to fetch users", "error");
    }
}

async function editUserRow(id) {
    try {
        toggleLoading(true);
        // Find user from the cached tables or query directly
        // We can fetch via users endpoint filtering by search query of ID, but since page items has it, we search list:
        // Actually, to make it robust, we query page or we filter local list
        const res = await apiRequest(`/admin/users?page=1&limit=200`);
        if (res.ok) {
            const data = await res.json();
            const u = data.users.find(user => user.user_id === parseInt(id));
            if (u) {
                document.getElementById('user-modal-title').innerText = "Edit User";
                document.getElementById('edit-user-id').value = u.user_id;
                document.getElementById('user-name').value = u.name;
                document.getElementById('user-email').value = u.email;
                document.getElementById('password-group').style.display = 'none'; // don't force pwd change
                document.getElementById('user-password').required = false;
                document.getElementById('user-password').value = '';
                document.getElementById('user-role').value = u.role;
                document.getElementById('user-dept').value = u.dept_id || '';
                
                const studentFields = document.getElementById('student-only-fields');
                if (u.role === 'student') {
                    studentFields.style.display = 'block';
                    document.getElementById('student-roll').value = u.roll_number || '';
                    document.getElementById('student-semester').value = u.semester || '';
                    document.getElementById('student-roll').required = true;
                    document.getElementById('student-semester').required = true;
                } else {
                    studentFields.style.display = 'none';
                    document.getElementById('student-roll').required = false;
                    document.getElementById('student-semester').required = false;
                }
                
                document.getElementById('user-modal').classList.remove('hidden');
            }
        }
    } catch (e) {
        showToast("Failed to load user details", "error");
    } finally {
        toggleLoading(false);
    }
}

async function deleteUserRow(id) {
    const confirm = await showConfirm("Delete User", "Are you sure you want to soft delete this user? Their account will be deactivated, but their historic attendance logs will be preserved.");
    if (confirm) {
        try {
            toggleLoading(true);
            const res = await apiRequest(`/admin/users/${id}`, 'DELETE');
            if (res.ok) {
                showToast("User deactivated successfully", "success");
                loadUsers();
            } else {
                const err = await res.json();
                showToast(err.msg || "Failed to delete user", "error");
            }
        } catch (e) {
            showToast("Server communication error", "error");
        } finally {
            toggleLoading(false);
        }
    }
}

// ===================================
// ADMIN SUBJECTS CRUD IMPLEMENTATION
// ===================================
let instructorsCache = [];

async function initAdminSubjects() {
    await loadDepartments();
    await loadInstructors();
    await loadSubjects();
    
    const deptFilter = document.getElementById('subject-filter-dept');
    if (deptFilter) {
        deptFilter.addEventListener('change', () => {
            loadSubjects();
        });
    }
    
    // Bind Add Modal buttons
    const addBtn = document.getElementById('add-subject-btn');
    const modal = document.getElementById('subject-modal');
    const closeBtn = document.getElementById('subject-modal-close');
    const cancelBtn = document.getElementById('subject-modal-cancel');
    const form = document.getElementById('subject-form');
    
    if (addBtn && modal) {
        addBtn.addEventListener('click', () => {
            form.reset();
            modal.classList.remove('hidden');
        });
    }
    
    const closeModal = () => modal.classList.add('hidden');
    if (closeBtn) closeBtn.addEventListener('click', closeModal);
    if (cancelBtn) cancelBtn.addEventListener('click', closeModal);
    
    if (form) {
        setupFormValidation('subject-form');
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const subject_code = document.getElementById('sub-code').value.strip ? document.getElementById('sub-code').value.strip() : document.getElementById('sub-code').value;
            const subject_name = document.getElementById('sub-name').value.strip ? document.getElementById('sub-name').value.strip() : document.getElementById('sub-name').value;
            const dept_id = parseInt(document.getElementById('sub-dept').value);
            const semester = parseInt(document.getElementById('sub-sem').value);
            const total_weeks = parseInt(document.getElementById('sub-weeks').value);
            const teacher_id = document.getElementById('sub-teacher').value;
            
            const payload = {
                subject_code,
                subject_name,
                dept_id,
                semester,
                total_weeks,
                teacher_id: teacher_id ? parseInt(teacher_id) : null
            };
            
            const submitBtn = form.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerHTML;
            
            try {
                submitBtn.disabled = true;
                submitBtn.innerHTML = `<span class="btn-spinner"></span> Saving...`;
                toggleLoading(true);
                const res = await apiRequest('/admin/subjects', 'POST', payload);
                if (res.ok) {
                    showToast("Subject created successfully", "success");
                    closeModal();
                    loadSubjects();
                } else {
                    const err = await res.json();
                    showToast(err.msg || "Failed to save subject", "error");
                }
            } catch (err) {
                showToast("Connection error", "error");
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = originalText;
                toggleLoading(false);
            }
        });
    }
    
    // Bind Department Filter
    const filterDept = document.getElementById('subject-filter-dept');
    if (filterDept) {
        filterDept.addEventListener('change', () => {
            loadSubjects();
        });
    }
    
    // Bind Timetable Modal buttons
    const timetableModal = document.getElementById('timetable-modal');
    const timetableClose = document.getElementById('timetable-modal-close');
    const timetableCancel = document.getElementById('timetable-modal-cancel');
    const timetableForm = document.getElementById('timetable-form');
    
    const closeTimetable = () => {
        if (timetableModal) timetableModal.classList.add('hidden');
    };
    if (timetableClose) timetableClose.addEventListener('click', closeTimetable);
    if (timetableCancel) timetableCancel.addEventListener('click', closeTimetable);
    
    if (timetableForm) {
        setupFormValidation('timetable-form');
        timetableForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const subject_id = parseInt(document.getElementById('timetable-subject-id').value);
            const day_of_week = document.getElementById('timetable-day').value;
            const start_time = document.getElementById('timetable-start').value;
            const end_time = document.getElementById('timetable-end').value;
            
            const submitBtn = timetableForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerHTML;
            
            try {
                submitBtn.disabled = true;
                submitBtn.innerHTML = `<span class="btn-spinner"></span> Adding...`;
                toggleLoading(true);
                
                const res = await apiRequest('/admin/timetable', 'POST', {
                    subject_id,
                    day_of_week,
                    start_time,
                    end_time
                });
                
                if (res.ok) {
                    showToast("Timetable slot added successfully!", "success");
                    closeTimetable();
                    loadSubjects();
                } else {
                    const err = await res.json();
                    showToast(err.msg || "Failed to add slot", "error");
                }
            } catch (err) {
                showToast("Connection error", "error");
            } finally {
                submitBtn.disabled = false;
                submitBtn.innerHTML = originalText;
                toggleLoading(false);
            }
        });
    }
}

async function loadInstructors() {
    try {
        const res = await apiRequest('/admin/users?role=teacher&limit=200');
        if (res.ok) {
            const data = await res.json();
            instructorsCache = data.users;
            const teacherSelect = document.getElementById('sub-teacher');
            if (teacherSelect) {
                clearChildren(teacherSelect);
                teacherSelect.appendChild(createElement('option', { value: '', text: 'Select Instructor (Optional)' }));
                instructorsCache.forEach(t => {
                    const opt = document.createElement('option');
                    opt.value = t.user_id;
                    opt.innerText = t.name;
                    teacherSelect.appendChild(opt);
                });
            }
        }
    } catch (e) {
        console.error("Failed to load instructors", e);
    }
}

async function loadSubjects() {
    const deptFilterSelect = document.getElementById('subject-filter-dept');
    const deptFilterVal = deptFilterSelect ? deptFilterSelect.value : '';
    
    try {
        const res = await apiRequest('/admin/subjects');
        if (res.ok) {
            const data = await res.json();
            const tbody = document.getElementById('subjects-table-body');
            clearChildren(tbody);
            
            // Filter data
            const filteredData = deptFilterVal 
                ? data.filter(s => s.dept_id === parseInt(deptFilterVal)) 
                : data;
            
            if (filteredData.length === 0) {
                appendEmptyRow(tbody, 8, 'No subjects registered');
            } else {
                filteredData.forEach(s => {
                    const row = document.createElement('tr');
                    const instructors = s.teachers && s.teachers.length > 0 ? s.teachers.join(', ') : 'None assigned';
                    
                    const tdCode = document.createElement('td');
                    const code = document.createElement('code');
                    code.textContent = s.subject_code;
                    tdCode.appendChild(code);
                    
                    const tdName = document.createElement('td');
                    const bName = document.createElement('b');
                    bName.textContent = s.subject_name;
                    tdName.appendChild(bName);
                    
                    const tdDept = document.createElement('td');
                    tdDept.textContent = s.department_name || 'N/A';
                    
                    const tdSem = document.createElement('td');
                    tdSem.textContent = `Semester ${s.semester || 'N/A'}`;
                    
                    const tdWeeks = document.createElement('td');
                    tdWeeks.textContent = `${s.total_weeks} Weeks`;
                    
                    const tdTeacher = document.createElement('td');
                    tdTeacher.textContent = instructors;
                    
                    const tdSlots = document.createElement('td');
                    if (s.slots && s.slots.length > 0) {
                        s.slots.forEach(slot => {
                            const badgeSlot = badge(slot, 'badge-info');
                            badgeSlot.style.marginRight = '5px';
                            badgeSlot.style.marginBottom = '5px';
                            tdSlots.appendChild(badgeSlot);
                        });
                    } else {
                        tdSlots.appendChild(document.createTextNode('No slots configured'));
                    }
                    
                    const tdActions = document.createElement('td');
                    const addSlotBtn = document.createElement('button');
                    addSlotBtn.className = 'btn btn-primary btn-sm add-slot-btn';
                    addSlotBtn.setAttribute('data-id', s.subject_id);
                    addSlotBtn.setAttribute('data-name', s.subject_name);
                    const plusIcon = document.createElement('i');
                    plusIcon.className = 'fa-solid fa-plus';
                    addSlotBtn.appendChild(plusIcon);
                    addSlotBtn.appendChild(document.createTextNode(' Add Slot'));
                    tdActions.appendChild(addSlotBtn);
                    
                    row.appendChild(tdCode);
                    row.appendChild(tdName);
                    row.appendChild(tdDept);
                    row.appendChild(tdSem);
                    row.appendChild(tdWeeks);
                    row.appendChild(tdTeacher);
                    row.appendChild(tdSlots);
                    row.appendChild(tdActions);
                    
                    tbody.appendChild(row);
                });
                
                // Bind Add Slot Buttons
                document.querySelectorAll('.add-slot-btn').forEach(btn => {
                    btn.addEventListener('click', () => {
                        const sId = btn.getAttribute('data-id');
                        document.getElementById('timetable-subject-id').value = sId;
                        document.getElementById('timetable-form').reset();
                        document.getElementById('timetable-modal').classList.remove('hidden');
                    });
                });
            }
        }
    } catch (e) {
        showToast("Failed to load subjects list", "error");
    }
}

// ===================================
// STUDENT DASHBOARD IMPLEMENTATION
// ===================================
// ===================================
// STUDENT DASHBOARD IMPLEMENTATION
// ===================================
async function initStudentDashboard() {
    try {
        toggleLoading(true);
        const res = await apiRequest('/student/dashboard');
        if (res.ok) {
            const data = await res.json();
            
            // Set student meta details
            document.getElementById('student-name-val').innerText = data.student_name;
            document.getElementById('student-roll-val').innerText = data.roll_number;
            document.getElementById('student-semester-val').innerText = `Semester ${data.semester}`;
            document.getElementById('student-dept-val').innerText = data.department;
            
            // Time-aware greeting (Section 3.8)
            const hour = new Date().getHours();
            let greeting = "Good evening";
            if (hour < 12) greeting = "Good morning";
            else if (hour < 17) greeting = "Good afternoon";
            
            const firstName = data.student_name.split(' ')[0] || 'Student';
            document.getElementById('student-welcome-banner').innerHTML = `${greeting}, <span style="color: var(--color-accent);">${escapeHTML(firstName)}</span>!`;

            // Calculate overall statistics
            let totalPresent = 0;
            let totalAbsent = 0;
            let totalLeave = 0;
            let totalClasses = 0;
            let atRiskCount = 0;
            
            data.subjects.forEach(sub => {
                totalPresent += sub.present;
                totalAbsent += sub.absent;
                totalLeave += sub.leave;
                totalClasses += sub.total;
                if (sub.at_risk) {
                    atRiskCount++;
                }
            });
            
            const totalDenominator = totalClasses - totalLeave;
            const overallPct = totalDenominator > 0 ? round((totalPresent / totalDenominator) * 100.0, 2) : 100.0;
            
            // Helper round for decimals
            function round(value, decimals) {
                return Number(Math.round(value + 'e' + decimals) + 'e-' + decimals);
            }
            
            // Animate values
            animateValue(document.getElementById('student-overall-attendance'), 0, overallPct, 1500, '%');
            animateValue(document.getElementById('student-subjects-count'), 0, data.subjects.length, 1500);
            animateValue(document.getElementById('student-at-risk-count'), 0, atRiskCount, 1500);
            
            // Highlight at-risk card
            const riskCard = document.getElementById('student-at-risk-card');
            if (riskCard) {
                if (atRiskCount > 0) {
                    riskCard.classList.add('warning-card');
                } else {
                    riskCard.classList.remove('warning-card');
                }
            }
            
            // 1. Recovery Calculator Cards
            const grid = document.getElementById('student-subjects-grid');
            clearChildren(grid);
            
            // 2. Breakdown Table
            const tbody = document.getElementById('student-breakdown-body');
            clearChildren(tbody);
            
            if (data.subjects.length === 0) {
                // Empty state for grid
                const emptyDiv = createElement('div', { className: 'empty-state' });
                const svgHTML = `
                    <svg class="empty-state-svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                        <circle cx="12" cy="12" r="10"></circle>
                        <path d="M12 8v4"></path>
                        <path d="M12 16h.01"></path>
                    </svg>
                `;
                const svgDiv = document.createElement('div');
                svgDiv.innerHTML = svgHTML.trim();
                emptyDiv.appendChild(svgDiv.firstChild);
                emptyDiv.appendChild(createElement('p', { className: 'empty-state-text', text: 'No subjects enrolled yet.' }));
                grid.appendChild(emptyDiv);

                appendEmptyRow(tbody, 7, 'No subjects enrolled yet.');
            } else {
                data.subjects.forEach(sub => {
                    // Draw Recovery Card
                    const card = document.createElement('div');
                    card.className = 'subject-card glass';
                    
                    let badgeClass = 'badge-success';
                    let badgeText = 'ON TRACK';
                    if (sub.cannot_recover) {
                        badgeClass = 'badge-danger';
                        badgeText = 'CANNOT RECOVER';
                    } else if (sub.at_risk) {
                        badgeClass = 'badge-warning';
                        badgeText = 'AT RISK';
                    }
                    
                    let progressClass = 'progress-green';
                    if (sub.percentage < 75.0) progressClass = 'progress-red';
                    else if (sub.percentage <= 85.0) progressClass = 'progress-yellow';
                    
                    card.appendChild(createElement('div', { className: 'subject-code', text: sub.subject_code }));
                    card.appendChild(createElement('h4', { text: sub.subject_name }));
                    
                    const progressWrap = createElement('div', { style: { marginTop: '15px' } });
                    const progressHeader = createElement('div', {
                        style: {
                            display: 'flex',
                            justifyContent: 'space-between',
                            fontSize: '0.8rem',
                            marginBottom: '3px'
                        }
                    });
                    progressHeader.appendChild(createElement('span', { text: 'Attendance' }));
                    progressHeader.appendChild(boldText(`${sub.percentage}% / Target 75%`));
                    progressWrap.appendChild(progressHeader);
                    
                    const progressContainer = createElement('div', { className: 'progress-bar-container' });
                    const pct = Math.max(0, Math.min(100, parseFloat(sub.percentage) || 0));
                    progressContainer.appendChild(createElement('div', {
                        className: `progress-bar ${progressClass}`,
                        style: { width: `${pct}%` }
                    }));
                    progressWrap.appendChild(progressContainer);
                    card.appendChild(progressWrap);
                    
                    const statsRow = createElement('div', { className: 'subject-stats-row' });
                    statsRow.appendChild(createElement('div', { className: 'sub-stat' },
                        [createElement('span', { className: 'stat-label', text: 'Present' }),
                         createElement('span', { className: 'stat-value', text: sub.present })]
                    ));
                    statsRow.appendChild(createElement('div', { className: 'sub-stat' },
                        [createElement('span', { className: 'stat-label', text: 'Absent' }),
                         createElement('span', { className: 'stat-value', text: sub.absent })]
                    ));
                    statsRow.appendChild(createElement('div', { className: 'sub-stat' },
                        [createElement('span', { className: 'stat-label', text: 'Leave' }),
                         createElement('span', { className: 'stat-value', text: sub.leave })]
                    ));
                    card.appendChild(statsRow);
                    
                    const badgeRow = createElement('div', { className: 'risk-badge-row' });
                    badgeRow.appendChild(badge(badgeText, badgeClass));
                    
                    let recoverInfo = `Needed: ${sub.needed} class(es)`;
                    if (sub.cannot_recover) recoverInfo = 'Cannot recover';
                    badgeRow.appendChild(createElement('small', {
                        className: 'text-muted',
                        text: recoverInfo
                    }));
                    card.appendChild(badgeRow);
                    grid.appendChild(card);
                    
                    // Draw Table Row
                    const tr = document.createElement('tr');
                    tr.appendChild(createElement('td', {}, [codeText(sub.subject_code)]));
                    tr.appendChild(createElement('td', {}, [boldText(sub.subject_name)]));
                    tr.appendChild(tableCell(sub.present));
                    tr.appendChild(tableCell(sub.absent));
                    tr.appendChild(tableCell(sub.leave));
                    tr.appendChild(tableCell(sub.total));
                    
                    let tblColorClass = 'text-success-bright';
                    let tblWarningIcon = '';
                    if (sub.percentage < 75.0) {
                        tblColorClass = 'text-danger-bright';
                        tblWarningIcon = '<i class="fa-solid fa-triangle-exclamation"></i> ';
                    } else if (sub.percentage <= 84.99) {
                        tblColorClass = 'text-warning-bright';
                    }
                    
                    const pctTd = createElement('td', { className: tblColorClass });
                    pctTd.innerHTML = `${tblWarningIcon}${sub.percentage}%`;
                    tr.appendChild(pctTd);
                    
                    tbody.appendChild(tr);
                });
            }

            // Bind Report Download button with Loading Spinner
            const dlBtn = document.getElementById('student-download-report-btn');
            if (dlBtn) {
                dlBtn.addEventListener('click', () => {
                    const originalText = dlBtn.innerHTML;
                    dlBtn.disabled = true;
                    dlBtn.innerHTML = `<span class="btn-spinner"></span> Generating Report...`;
                    
                    window.location.href = '/api/v1/student/attendance/export';
                    
                    setTimeout(() => {
                        dlBtn.disabled = false;
                        dlBtn.innerHTML = originalText;
                    }, 3000);
                });
            }
        }
    } catch (e) {
        showToast("Failed to load student dashboard details", "error");
    } finally {
        toggleLoading(false);
    }
}

// ═══════════════════════════════════════════════════════════════
// APP INITIALIZATION & SIDEBAR MANAGEMENT
// ═══════════════════════════════════════════════════════════════

function initSidebar() {
    const sidebar = document.getElementById('app-sidebar');
    const toggleBtn = document.getElementById('sidebar-toggle');
    const pageLinks = document.querySelectorAll('.nav-link');
    
    if (toggleBtn) {
        toggleBtn.addEventListener('click', () => {
            if (sidebar) {
                sidebar.classList.toggle('open');
            }
        });
    }
    
    // Close sidebar when clicking a link
    pageLinks.forEach(link => {
        link.addEventListener('click', () => {
            if (sidebar) {
                sidebar.classList.remove('open');
            }
        });
    });
    
    // Highlight active nav link
    const currentPath = window.location.pathname;
    pageLinks.forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
            link.setAttribute('aria-current', 'page');
        } else {
            link.classList.remove('active');
            link.removeAttribute('aria-current');
        }
    });
}

function setupSidebarToggle() {
    const toggleBtn = document.getElementById('sidebar-toggle');
    const sidebar = document.getElementById('app-sidebar');
    
    if (!toggleBtn || !sidebar) return;
    
    toggleBtn.setAttribute('aria-label', 'Toggle Sidebar');
    toggleBtn.setAttribute('aria-expanded', 'false');
    
    toggleBtn.addEventListener('click', () => {
        const isOpen = sidebar.classList.toggle('open');
        toggleBtn.setAttribute('aria-expanded', isOpen);
    });
}

function updateDateTime() {
    const display = document.getElementById('header-datetime');
    if (!display) return;
    
    const now = new Date();
    const options = { weekday: 'short', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' };
    display.textContent = now.toLocaleDateString('en-US', options);
    
    // Update every minute
    setInterval(() => {
        const updated = new Date();
        display.textContent = updated.toLocaleDateString('en-US', options);
    }, 60000);
}

// (initApp removed — auth/profile loading is handled by loadUserProfile() above)
