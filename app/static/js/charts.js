// Chart instances
let subjectChart = null;
let pieChart = null;
let trendChart = null;

async function initTeacherDashboard() {
    try {
        toggleLoading(true);
        const res = await apiRequest('/teacher/dashboard');
        if (res.ok) {
            const data = await res.json();
            
            // Set counts with animations (Section 4.6)
            const atRiskEl = document.getElementById('teacher-at-risk-count');
            const subCountEl = document.getElementById('teacher-subject-count');
            
            if (atRiskEl) animateValue(atRiskEl, 0, data.at_risk_count, 1500);
            if (subCountEl) animateValue(subCountEl, 0, data.subject_wise_avg.length, 1500);
            
            // Toggle color on at risk card if count > 0
            const riskCard = document.getElementById('at-risk-stat-card');
            if (riskCard) {
                if (data.at_risk_count > 0) {
                    riskCard.classList.add('warning-card');
                } else {
                    riskCard.classList.remove('warning-card');
                }
            }

            // Populate subject table
            const tbody = document.getElementById('teacher-subjects-table-body');
            clearChildren(tbody);
            
            // Fetch full subject names to show semester details and compute unique student list
            const subRes = await apiRequest('/teacher/subjects');
            let assignedFull = [];
            let uniqueStudents = new Set();
            let atRiskStudents = [];

            if (subRes.ok) {
                assignedFull = await subRes.json();
                
                const promises = assignedFull.map(async (sub) => {
                    // Fetch student rosters in parallel
                    const stdRes = await apiRequest(`/teacher/students/${sub.subject_id}`);
                    if (stdRes.ok) {
                        const students = await stdRes.json();
                        students.forEach(s => uniqueStudents.add(s.student_id));
                    }
                    
                    // Fetch predictions in parallel to find at-risk students
                    const predRes = await apiRequest(`/teacher/prediction/${sub.subject_id}`);
                    if (predRes.ok) {
                        const preds = await predRes.json();
                        preds.forEach(p => {
                            if (p.at_risk || p.cannot_recover) {
                                atRiskStudents.push({
                                    name: p.name,
                                    roll_number: p.roll_number,
                                    subject_name: sub.subject_name,
                                    percentage: p.current_pct,
                                    cannot_recover: p.cannot_recover
                                });
                            }
                        });
                    }
                });
                await Promise.all(promises);
            }

            // Animate unique students count
            const studentsTaughtEl = document.getElementById('teacher-students-count');
            if (studentsTaughtEl) animateValue(studentsTaughtEl, 0, uniqueStudents.size, 1500);

            // Populate subject averages table
            if (data.subject_wise_avg.length === 0) {
                appendEmptyRow(tbody, 4, 'No assigned subjects found.');
            } else {
                data.subject_wise_avg.forEach(sub => {
                    const row = document.createElement('tr');
                    const fullSub = assignedFull.find(s => s.subject_code === sub.subject_code);
                    const semester = fullSub ? `Semester ${fullSub.semester}` : 'N/A';
                    const sId = fullSub ? fullSub.subject_id : '';

                    const codeCell = createElement('td');
                    codeCell.appendChild(codeText(sub.subject_code || ''));
                    row.appendChild(codeCell);

                    const nameCell = createElement('td');
                    nameCell.appendChild(boldText(sub.subject_name || ''));
                    row.appendChild(nameCell);
                    row.appendChild(tableCell(semester));

                    const actionCell = createElement('td');
                    const link = createElement('a', {
                        className: 'btn btn-primary btn-sm',
                        href: `/teacher/attendance/${encodeURIComponent(sId)}`
                    });
                    link.appendChild(createElement('i', { className: 'fa-solid fa-clipboard-user' }));
                    appendText(link, ' Mark Attendance');
                    actionCell.appendChild(link);
                    row.appendChild(actionCell);
                    tbody.appendChild(row);
                });
            }

            // Populate At-Risk Students table
            const riskTbody = document.getElementById('teacher-at-risk-table-body');
            if (riskTbody) {
                clearChildren(riskTbody);
                if (atRiskStudents.length === 0) {
                    appendEmptyRow(riskTbody, 5, 'No at-risk students registered in your subjects.');
                } else {
                    atRiskStudents.forEach(p => {
                        const row = document.createElement('tr');
                        row.appendChild(tableCell(p.name));
                        row.appendChild(tableCell(p.roll_number));
                        row.appendChild(tableCell(p.subject_name));
                        
                        const pctCell = tableCell(`${p.percentage}%`);
                        pctCell.style.color = 'var(--color-danger)';
                        pctCell.style.fontWeight = 'bold';
                        row.appendChild(pctCell);
                        
                        const badgeCell = document.createElement('td');
                        if (p.cannot_recover) {
                            badgeCell.appendChild(badge('CANNOT RECOVER', 'badge-danger'));
                        } else {
                            badgeCell.appendChild(badge('AT RISK', 'badge-warning'));
                        }
                        row.appendChild(badgeCell);
                        riskTbody.appendChild(row);
                    });
                }
            }

            // Draw Charts
            drawCharts(data);
        }
    } catch (e) {
        showToast("Failed to fetch dashboard chart analytics", "error");
    } finally {
        toggleLoading(false);
    }
}

function drawCharts(data) {
    // Section 9.1 global configuration
    Chart.defaults.color = '#94a3b8';
    Chart.defaults.borderColor = '#2e3250';
    Chart.defaults.font.family = 'Inter, sans-serif';
    Chart.defaults.font.size = 12;

    // 1. Subject Wise Average Bar Chart
    const subCtx = document.getElementById('subjectAvgChart');
    if (subCtx) {
        if (subjectChart) subjectChart.destroy();
        
        const ctx = subCtx.getContext('2d');
        const gradient = ctx.createLinearGradient(0, 0, 0, subCtx.height || 200);
        gradient.addColorStop(0, '#6c63ff');
        gradient.addColorStop(1, '#3b82f6');

        subjectChart = new Chart(subCtx, {
            type: 'bar',
            data: {
                labels: data.subject_wise_avg.map(s => s.subject_code),
                datasets: [{
                    label: 'Average Attendance %',
                    data: data.subject_wise_avg.map(s => s.avg_pct),
                    backgroundColor: gradient,
                    hoverBackgroundColor: '#7f78ff',
                    borderColor: '#6c63ff',
                    borderWidth: 1,
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        grid: {
                            color: 'transparent'
                        }
                    },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: { callback: value => `${value}%` },
                        grid: {
                            color: '#2e3250'
                        }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (context) => ` Average: ${context.raw.toFixed(1)}%`
                        }
                    }
                }
            }
        });
    }

    // 2. Status Breakdown Doughnut Chart (Section 9.4)
    const pieCtx = document.getElementById('statusPieChart');
    if (pieCtx) {
        if (pieChart) pieChart.destroy();
        
        const breakdown = data.status_breakdown;
        
        pieChart = new Chart(pieCtx, {
            type: 'doughnut',
            data: {
                labels: ['PRESENT', 'ABSENT', 'LEAVE'],
                datasets: [{
                    data: [breakdown.present_pct, breakdown.absent_pct, breakdown.leave_pct],
                    backgroundColor: [
                        'rgba(34, 197, 94, 0.6)', // success green
                        'rgba(239, 68, 68, 0.6)',  // danger red
                        'rgba(245, 158, 11, 0.6)'   // warning yellow
                    ],
                    borderColor: [
                        '#22c55e',
                        '#ef4444',
                        '#f59e0b'
                    ],
                    borderWidth: 1.5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '70%',
                plugins: {
                    legend: { 
                        position: 'bottom',
                        labels: {
                            padding: 15,
                            boxWidth: 12
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => ` ${context.label}: ${context.raw.toFixed(1)}%`
                        }
                    }
                },
                // Render text at center of doughnut
                plugins_extra: [{
                    id: 'centreLabel',
                    beforeDraw(chart) {
                        const { ctx } = chart;
                        ctx.save();
                        
                        const xCoor = chart.getDatasetMeta(0).data[0].x;
                        const yCoor = chart.getDatasetMeta(0).data[0].y;
                        
                        ctx.restore();
                        ctx.font = 'bold 16px Inter, sans-serif';
                        ctx.textBaseline = 'middle';
                        ctx.fillStyle = '#f1f5f9';
                        const text = `${breakdown.present_pct.toFixed(0)}%`;
                        const textX = Math.round(xCoor - ctx.measureText(text).width / 2);
                        const textY = yCoor - 10;
                        ctx.fillText(text, textX, textY);
                        
                        ctx.font = '600 11px Inter, sans-serif';
                        ctx.fillStyle = '#94a3b8';
                        const label = 'Present';
                        const labelX = Math.round(xCoor - ctx.measureText(label).width / 2);
                        const labelY = yCoor + 10;
                        ctx.fillText(label, labelX, labelY);
                        ctx.save();
                    }
                }]
            },
            plugins: [{
                id: 'centreLabel',
                beforeDraw(chart) {
                    const { ctx } = chart;
                    ctx.save();
                    
                    const meta = chart.getDatasetMeta(0);
                    if (!meta || !meta.data || meta.data.length === 0) return;
                    
                    const xCoor = meta.data[0].x;
                    const yCoor = meta.data[0].y;
                    
                    ctx.restore();
                    ctx.font = 'bold 18px Inter, sans-serif';
                    ctx.textBaseline = 'middle';
                    ctx.fillStyle = '#f1f5f9';
                    const text = `${breakdown.present_pct.toFixed(0)}%`;
                    const textX = Math.round(xCoor - ctx.measureText(text).width / 2);
                    const textY = yCoor - 8;
                    ctx.fillText(text, textX, textY);
                    
                    ctx.font = '600 10px Inter, sans-serif';
                    ctx.fillStyle = '#94a3b8';
                    const label = 'PRESENT';
                    const labelX = Math.round(xCoor - ctx.measureText(label).width / 2);
                    const labelY = yCoor + 10;
                    ctx.fillText(label, labelX, labelY);
                    ctx.save();
                }
            }]
        });
    }

    // 3. Monthly Trend Line Chart (Section 9.3)
    const trendCtx = document.getElementById('monthlyTrendChart');
    if (trendCtx) {
        if (trendChart) trendChart.destroy();
        
        const ctx = trendCtx.getContext('2d');
        const gradient = ctx.createLinearGradient(0, 0, 0, trendCtx.height || 200);
        gradient.addColorStop(0, 'rgba(108, 99, 255, 0.15)');
        gradient.addColorStop(1, 'rgba(108, 99, 255, 0)');

        trendChart = new Chart(trendCtx, {
            type: 'line',
            data: {
                labels: data.monthly_trend.map(m => m.month),
                datasets: [{
                    label: 'Overall Average Attendance %',
                    data: data.monthly_trend.map(m => m.avg_pct),
                    backgroundColor: gradient,
                    borderColor: '#6c63ff',
                    borderWidth: 2,
                    tension: 0.4, // Smooth curve (Section 9.3)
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
                        ticks: { callback: value => `${value}%` },
                        grid: {
                            color: '#2e3250'
                        }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (context) => ` ${context.label}: ${context.raw.toFixed(1)}%`
                        }
                    }
                }
            }
        });
    }
}
