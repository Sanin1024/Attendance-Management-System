// Attendance marking page and reporting scripts
let rosterStudents = [];
let activeSubjectId = null;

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

// --------------------------------------------
// 1. ATTENDANCE MARKING CONTROLLER
// --------------------------------------------
async function initAttendanceMarking(subjectId) {
    activeSubjectId = subjectId && subjectId !== 'null' ? parseInt(subjectId) : null;
    
    // Set default date to today
    const dateInput = document.getElementById('marking-date');
    if (dateInput) {
        const today = new Date().toISOString().split('T')[0];
        dateInput.value = today;
        dateInput.max = today; // Max date is today (cannot select future)
    }
    
    // Fetch and populate Assigned Subjects dropdown
    await loadMarkingSubjectsDropdown();
    
    // Bind change listener on subject dropdown
    const subjectSelect = document.getElementById('marking-subject-select');
    if (subjectSelect) {
        subjectSelect.addEventListener('change', async (e) => {
            activeSubjectId = e.target.value ? parseInt(e.target.value) : null;
            await reloadMarkingRoster();
        });
    }

    // Bind change listener on date picker
    if (dateInput) {
        dateInput.addEventListener('change', async () => {
            await reloadMarkingRoster();
        });
    }
    
    // Bind bulk action buttons (Mark All Present/Absent)
    const markAllPresentBtn = document.getElementById('mark-all-present-btn');
    const markAllAbsentBtn = document.getElementById('mark-all-absent-btn');
    
    if (markAllPresentBtn) {
        markAllPresentBtn.addEventListener('click', () => {
            setAllRosterStatuses('PRESENT');
        });
    }
    if (markAllAbsentBtn) {
        markAllAbsentBtn.addEventListener('click', () => {
            setAllRosterStatuses('ABSENT');
        });
    }

    // Bind save button
    const form = document.getElementById('attendance-grid-form');
    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            await saveAttendanceGrid();
        });
    }
    
    // Bind Bulk Upload modal handlers
    const triggerBtn = document.getElementById('trigger-bulk-modal');
    const bulkModal = document.getElementById('bulk-upload-modal');
    const bulkClose = document.getElementById('bulk-modal-close');
    const bulkCancel = document.getElementById('bulk-modal-cancel');
    const bulkForm = document.getElementById('bulk-upload-form');
    
    if (triggerBtn && bulkModal) {
        triggerBtn.addEventListener('click', () => {
            if (!activeSubjectId) {
                showToast("Please select a subject course first", "warning");
                return;
            }
            bulkForm.reset();
            bulkModal.classList.remove('hidden');
        });
    }
    
    const closeBulk = () => {
        if (bulkModal) bulkModal.classList.add('hidden');
    };
    if (bulkClose) bulkClose.addEventListener('click', closeBulk);
    if (bulkCancel) bulkCancel.addEventListener('click', closeBulk);
    
    if (bulkForm) {
        bulkForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            if (activeSubjectId) {
                await handleBulkUpload(activeSubjectId);
            }
        });
    }

    // Initial load if subjectId was provided via route parameter
    if (activeSubjectId) {
        if (subjectSelect) {
            subjectSelect.value = activeSubjectId;
        }
        await reloadMarkingRoster();
    }
}

async function loadMarkingSubjectsDropdown() {
    try {
        const res = await apiRequest('/teacher/subjects');
        if (res.ok) {
            const list = await res.json();
            const select = document.getElementById('marking-subject-select');
            if (select) {
                clearChildren(select);
                select.appendChild(createElement('option', { value: '', text: 'Select Subject' }));
                list.forEach(sub => {
                    const opt = document.createElement('option');
                    opt.value = sub.subject_id;
                    opt.innerText = `${sub.subject_name} (${sub.subject_code})`;
                    select.appendChild(opt);
                });
            }
        }
    } catch (e) {
        showToast("Failed to load subject options", "error");
    }
}

async function reloadMarkingRoster() {
    const tbody = document.getElementById('attendance-roster-body');
    const saveBtn = document.getElementById('save-attendance-btn');
    const bulkActions = document.getElementById('bulk-marking-actions');
    const summaryBanner = document.getElementById('attendance-summary-banner');
    const editBanner = document.getElementById('edit-mode-banner');
    
    if (!activeSubjectId) {
        // Clear grid and disable
        clearChildren(tbody);
        const row = createElement('tr');
        row.appendChild(createElement('td', {
            className: 'text-center text-muted',
            colSpan: 3,
            html: `<i class="fa-solid fa-book-open" style="font-size: 2rem; color: var(--color-border); margin-bottom: var(--space-2); display: block;" aria-hidden="true"></i>Please select a subject course to view the roster list.`
        }));
        tbody.appendChild(row);
        
        if (saveBtn) saveBtn.disabled = true;
        if (bulkActions) bulkActions.classList.add('hidden');
        if (summaryBanner) summaryBanner.classList.add('hidden');
        if (editBanner) editBanner.classList.add('hidden');
        document.getElementById('roster-count-badge').innerText = '0 Students';
        return;
    }

    const date = document.getElementById('marking-date').value;
    if (!date) {
        return;
    }

    try {
        toggleLoading(true);
        
        // 1. Fetch Students Roster
        const studentRes = await apiRequest(`/teacher/students/${activeSubjectId}`);
        if (!studentRes.ok) {
            showToast("Failed to fetch students roster", "error");
            return;
        }
        rosterStudents = await studentRes.json();
        
        // 2. Fetch Existing Attendance for Pre-filling
        const attendanceRes = await apiRequest(`/teacher/attendance?subject_id=${activeSubjectId}&date=${date}`);
        let existingRecords = [];
        if (attendanceRes.ok) {
            existingRecords = await attendanceRes.json();
        }
        
        // Show/hide Edit Mode banner
        const isEditMode = existingRecords.length > 0;
        if (isEditMode) {
            editBanner.classList.remove('hidden');
        } else {
            editBanner.classList.add('hidden');
        }

        clearChildren(tbody);
        document.getElementById('roster-count-badge').innerText = `${rosterStudents.length} Student(s)`;
        
        if (rosterStudents.length === 0) {
            appendEmptyRow(tbody, 3, 'No students registered in this course.');
            if (saveBtn) saveBtn.disabled = true;
            if (bulkActions) bulkActions.classList.add('hidden');
            if (summaryBanner) summaryBanner.classList.add('hidden');
        } else {
            // Map existing status for quick lookup
            const attendanceMap = {};
            existingRecords.forEach(rec => {
                attendanceMap[rec.student_id] = rec.status;
            });

            rosterStudents.forEach(std => {
                const row = document.createElement('tr');
                
                const rollCell = createElement('td');
                rollCell.appendChild(codeText(std.roll_number || ''));
                row.appendChild(rollCell);

                const nameCell = createElement('td');
                nameCell.appendChild(boldText(std.name || ''));
                row.appendChild(nameCell);

                // Determine checked value (existing or default to PRESENT)
                const activeStatus = attendanceMap[std.student_id] || 'PRESENT';

                const statusCell = createElement('td', { style: { textAlign: 'center' } });
                const group = createElement('div', { className: 'status-btn-group' });
                
                [
                    ['PRESENT', 'p-badge', 'P'],
                    ['ABSENT', 'a-badge', 'A'],
                    ['LEAVE', 'l-badge', 'L']
                ].forEach(([value, badgeClass, labelText]) => {
                    const label = document.createElement('label');
                    
                    const input = createElement('input', {
                        type: 'radio',
                        name: `status-${std.student_id}`,
                        value: value,
                        checked: activeStatus === value
                    });
                    
                    // Add change listener to update summary on status toggle
                    input.addEventListener('change', updateRosterSummary);

                    const span = createElement('span', {
                        className: `status-badge ${badgeClass}`,
                        text: labelText
                    });
                    
                    label.appendChild(input);
                    label.appendChild(span);
                    group.appendChild(label);
                });
                
                statusCell.appendChild(group);
                row.appendChild(statusCell);
                tbody.appendChild(row);
            });
            
            if (saveBtn) saveBtn.disabled = false;
            if (bulkActions) bulkActions.classList.remove('hidden');
            if (summaryBanner) summaryBanner.classList.remove('hidden');
            
            // Calculate initial counts
            updateRosterSummary();
        }
    } catch (e) {
        showToast("Error loading class roster", "error");
    } finally {
        toggleLoading(false);
    }
}

function updateRosterSummary() {
    let present = 0;
    let absent = 0;
    let leave = 0;
    
    rosterStudents.forEach(std => {
        const radios = document.getElementsByName(`status-${std.student_id}`);
        for (const r of radios) {
            if (r.checked) {
                if (r.value === 'PRESENT') present++;
                else if (r.value === 'ABSENT') absent++;
                else if (r.value === 'LEAVE') leave++;
                break;
            }
        }
    });
    
    document.getElementById('summary-present-count').innerText = present;
    document.getElementById('summary-absent-count').innerText = absent;
    document.getElementById('summary-leave-count').innerText = leave;
}

function setAllRosterStatuses(status) {
    rosterStudents.forEach(std => {
        const radios = document.getElementsByName(`status-${std.student_id}`);
        for (const r of radios) {
            if (r.value === status) {
                r.checked = true;
                break;
            }
        }
    });
    updateRosterSummary();
    showToast(`All students marked as ${status}`, "info");
}

async function saveAttendanceGrid() {
    const saveBtn = document.getElementById('save-attendance-btn');
    const originalHtml = saveBtn.innerHTML;
    
    const date = document.getElementById('marking-date').value;
    if (!date) {
        showToast("Please select a date", "warning");
        return;
    }
    
    const records = [];
    rosterStudents.forEach(std => {
        const radios = document.getElementsByName(`status-${std.student_id}`);
        let selectedStatus = 'PRESENT';
        for (const r of radios) {
            if (r.checked) {
                selectedStatus = r.value;
                break;
            }
        }
        records.push({
            student_id: std.student_id,
            status: selectedStatus
        });
    });
    
    const payload = {
        subject_id: activeSubjectId,
        date: date,
        records: records
    };
    
    try {
        // Submit Button loading state (Section 4.1)
        saveBtn.disabled = true;
        saveBtn.innerHTML = `<span class="btn-spinner"></span> Saving...`;
        
        const res = await apiRequest('/teacher/attendance', 'POST', payload);
        if (res.ok) {
            showToast("Attendance marked successfully!", "success");
            // Reload grid to display edit mode
            await reloadMarkingRoster();
        } else {
            const err = await res.json();
            showToast(err.msg || "Failed to mark attendance", "error");
        }
    } catch (e) {
        showToast("Network communication failed", "error");
    } finally {
        saveBtn.disabled = false;
        saveBtn.innerHTML = originalHtml;
    }
}

async function handleBulkUpload(subjectId) {
    const fileInput = document.getElementById('bulk-csv-file');
    const file = fileInput.files[0];
    
    if (!file) {
        showToast("Please select a CSV file first", "warning");
        return;
    }
    
    if (file.size > 2 * 1024 * 1024) {
        showToast("File is too large. Max size allowed is 2MB", "error");
        return;
    }
    
    const formData = new FormData();
    formData.append('subject_id', subjectId);
    formData.append('file', file);
    
    try {
        toggleLoading(true);
        const res = await apiRequest('/teacher/attendance/bulk', 'POST', formData, true);
        const data = await res.json();
        
        if (res.ok) {
            showToast(`Bulk upload success! Inserted: ${data.inserted}, Updated: ${data.updated}`, "success");
            document.getElementById('bulk-upload-modal').classList.add('hidden');
            await reloadMarkingRoster();
        } else {
            if (res.status === 413) {
                 showToast("File too large. Maximum size 2MB or 500 rows exceeded.", "error");
            } else {
                 showToast(data.msg || "Failed to upload bulk CSV", "error");
            }
        }
    } catch (e) {
        showToast("Communication error during bulk import", "error");
    } finally {
        toggleLoading(false);
    }
}


// --------------------------------------------
// 2. TEACHER REPORTS CONTROLLER
// --------------------------------------------
let reportSubjectId = null;

async function initTeacherReports() {
    // Populate dropdown
    await loadTeacherSubjectsDropdown();
    
    // Set default date range to current semester start/end defaults (e.g. past 3 months to today)
    const startDateInput = document.getElementById('report-start-date');
    const endDateInput = document.getElementById('report-end-date');
    
    if (startDateInput && endDateInput) {
        const today = new Date();
        const past = new Date();
        past.setMonth(today.getMonth() - 3);
        
        endDateInput.value = today.toISOString().split('T')[0];
        startDateInput.value = past.toISOString().split('T')[0];
        
        // Listeners for date change
        startDateInput.addEventListener('change', reloadReportsData);
        endDateInput.addEventListener('change', reloadReportsData);
    }
    
    const select = document.getElementById('report-subject-select');
    if (select) {
        select.addEventListener('change', (e) => {
            reportSubjectId = e.target.value ? parseInt(e.target.value) : null;
            reloadReportsData();
        });
    }

    // Tabs navigation binding
    const tabSummaryBtn = document.getElementById('tab-btn-summary');
    const tabPredictionsBtn = document.getElementById('tab-btn-predictions');
    
    if (tabSummaryBtn && tabPredictionsBtn) {
        tabSummaryBtn.addEventListener('click', () => {
            tabSummaryBtn.classList.add('active');
            tabPredictionsBtn.classList.remove('active');
            document.getElementById('tab-summary').classList.remove('hidden');
            document.getElementById('tab-predictions').classList.add('hidden');
        });
        
        tabPredictionsBtn.addEventListener('click', () => {
            tabPredictionsBtn.classList.add('active');
            tabSummaryBtn.classList.remove('active');
            document.getElementById('tab-predictions').classList.remove('hidden');
            document.getElementById('tab-summary').classList.add('hidden');
        });
    }

    // Excel & PDF Downloads with Button Spinners (Section 3.7 & 4.1)
    const excelBtn = document.getElementById('btn-export-excel');
    const pdfBtn = document.getElementById('btn-export-pdf');
    
    if (excelBtn) {
        excelBtn.addEventListener('click', () => {
            if (reportSubjectId) {
                const originalHtml = excelBtn.innerHTML;
                excelBtn.disabled = true;
                excelBtn.innerHTML = `<span class="btn-spinner"></span> Exporting...`;
                
                const start = document.getElementById('report-start-date').value;
                const end = document.getElementById('report-end-date').value;
                window.location.href = `/api/v1/teacher/report/${reportSubjectId}/export?start_date=${start}&end_date=${end}`;
                
                // Reset after timeout since file download doesn't reload page
                setTimeout(() => {
                    excelBtn.disabled = false;
                    excelBtn.innerHTML = originalHtml;
                }, 2000);
            }
        });
    }

    if (pdfBtn) {
        pdfBtn.addEventListener('click', () => {
            if (reportSubjectId) {
                const originalHtml = pdfBtn.innerHTML;
                pdfBtn.disabled = true;
                pdfBtn.innerHTML = `<span class="btn-spinner"></span> Exporting...`;
                
                const start = document.getElementById('report-start-date').value;
                const end = document.getElementById('report-end-date').value;
                window.location.href = `/api/v1/teacher/report/${reportSubjectId}/pdf?start_date=${start}&end_date=${end}`;
                
                setTimeout(() => {
                    pdfBtn.disabled = false;
                    pdfBtn.innerHTML = originalHtml;
                }, 2000);
            }
        });
    }
}

async function loadTeacherSubjectsDropdown() {
    try {
        const res = await apiRequest('/teacher/subjects');
        if (res.ok) {
            const list = await res.json();
            const select = document.getElementById('report-subject-select');
            if (select) {
                clearChildren(select);
                select.appendChild(createElement('option', { value: '', text: 'Select Subject' }));
                list.forEach(sub => {
                    const opt = document.createElement('option');
                    opt.value = sub.subject_id;
                    opt.innerText = `${sub.subject_name} (${sub.subject_code})`;
                    select.appendChild(opt);
                });
            }
        }
    } catch (e) {
        showToast("Failed to load assigned subjects", "error");
    }
}

async function reloadReportsData() {
    if (reportSubjectId) {
        document.getElementById('report-actions-row').classList.remove('hidden');
        document.getElementById('report-tabs-container').classList.remove('hidden');
        await loadSummaryTab();
        await loadPredictionsTab();
    } else {
        document.getElementById('report-actions-row').classList.add('hidden');
        document.getElementById('report-tabs-container').classList.add('hidden');
    }
}

async function loadSummaryTab() {
    if (!reportSubjectId) return;
    
    const start = document.getElementById('report-start-date').value;
    const end = document.getElementById('report-end-date').value;
    
    let url = `/teacher/report/${reportSubjectId}`;
    const params = [];
    if (start) params.push(`start_date=${start}`);
    if (end) params.push(`end_date=${end}`);
    if (params.length > 0) {
        url += `?${params.join('&')}`;
    }
    
    try {
        toggleLoading(true);
        const res = await apiRequest(url);
        if (res.ok) {
            const data = await res.json();
            const tbody = document.getElementById('report-table-body');
            const atRiskBody = document.getElementById('report-at-risk-body');
            const atRiskContainer = document.getElementById('report-at-risk-container');
            
            clearChildren(tbody);
            clearChildren(atRiskBody);
            
            if (data.length === 0) {
                appendEmptyRow(tbody, 7, 'No attendance records found for this period.');
                atRiskContainer.classList.add('hidden');
            } else {
                let atRiskCount = 0;
                
                data.forEach(rec => {
                    const row = document.createElement('tr');
                    
                    // Colour-coded % logic (Section 3.7 & 5.3 contrast)
                    let textClass = 'text-success-custom';
                    let flagIcon = '';
                    if (rec.percentage < 75.0) {
                        textClass = 'text-danger-custom';
                        flagIcon = '<i class="fa-solid fa-triangle-exclamation" aria-hidden="true" style="margin-right:4px;"></i> ';
                    } else if (rec.percentage < 85.0) {
                        textClass = 'text-warning-custom';
                    }

                    const rollCell = createElement('td');
                    rollCell.appendChild(codeText(rec.roll_number || ''));
                    row.appendChild(rollCell);

                    const nameCell = createElement('td');
                    nameCell.appendChild(boldText(rec.name || ''));
                    row.appendChild(nameCell);
                    row.appendChild(tableCell(rec.present));
                    row.appendChild(tableCell(rec.absent));
                    row.appendChild(tableCell(rec.leave));
                    row.appendChild(tableCell(rec.total));

                    const pctCell = createElement('td', { style: { fontWeight: '700' } });
                    pctCell.innerHTML = `${flagIcon}<span class="${textClass}">${rec.percentage}%</span>`;
                    row.appendChild(pctCell);
                    tbody.appendChild(row);
                    
                    // At-Risk List populate
                    if (rec.percentage < 75.0) {
                        atRiskCount++;
                        const riskRow = document.createElement('tr');
                        
                        const rRollCell = createElement('td');
                        rRollCell.appendChild(codeText(rec.roll_number || ''));
                        riskRow.appendChild(rRollCell);
                        
                        const rNameCell = createElement('td');
                        rNameCell.appendChild(boldText(rec.name || ''));
                        riskRow.appendChild(rNameCell);
                        
                        const rPctCell = createElement('td', { style: { fontWeight: '700' } });
                        rPctCell.innerHTML = `<span class="text-danger-custom">${rec.percentage}%</span>`;
                        riskRow.appendChild(rPctCell);
                        
                        const rStatusCell = createElement('td');
                        rStatusCell.appendChild(badge('CRITICAL', 'badge-danger'));
                        riskRow.appendChild(rStatusCell);
                        
                        atRiskBody.appendChild(riskRow);
                    }
                });
                
                if (atRiskCount > 0) {
                    atRiskContainer.classList.remove('hidden');
                } else {
                    atRiskContainer.classList.add('hidden');
                }
            }
        }
    } catch (e) {
        showToast("Failed to load roster summary details", "error");
    } finally {
        toggleLoading(false);
    }
}

async function loadPredictionsTab() {
    if (!reportSubjectId) return;
    try {
        const res = await apiRequest(`/teacher/prediction/${reportSubjectId}`);
        if (res.ok) {
            const data = await res.json();
            const tbody = document.getElementById('prediction-table-body');
            clearChildren(tbody);
            
            if (data.length === 0) {
                appendEmptyRow(tbody, 6, 'No predictions available.');
            } else {
                data.forEach(pred => {
                    const row = document.createElement('tr');
                    
                    let riskBadge = badge('ON TRACK', 'badge-success');
                    if (pred.cannot_recover) {
                        riskBadge = badge('CANNOT RECOVER', 'badge-danger');
                    } else if (pred.at_risk) {
                        riskBadge = badge('AT RISK', 'badge-warning');
                    }

                    const rollCell = createElement('td');
                    rollCell.appendChild(codeText(pred.roll_number || ''));
                    row.appendChild(rollCell);

                    const nameCell = createElement('td');
                    nameCell.appendChild(boldText(pred.name || ''));
                    row.appendChild(nameCell);
                    row.appendChild(tableCell(`${pred.current_pct}%`));
                    row.appendChild(tableCell(pred.classes_remaining));
                    row.appendChild(tableCell(pred.needed));
                    const riskCell = createElement('td');
                    riskCell.appendChild(riskBadge);
                    row.appendChild(riskCell);
                    tbody.appendChild(row);
                });
            }
        }
    } catch (e) {
        console.error("Failed to load predictions details", e);
    }
}
