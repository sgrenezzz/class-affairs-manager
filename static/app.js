// ---------- 班级事务管理系统 前端逻辑 ----------
// 模块：班级事务 / 学生名单 / 学院管理 / 专业管理（通过 fetch 调用 Flask API，数据存 SQLite）。

const statusMap = {
    active: { label: '在读', className: 'active', icon: 'fa-check-circle' },
    leave: { label: '请假/休学', className: 'leave', icon: 'fa-clock' }
};

const affairStatusMap = {
    pending: { label: '待办', className: 'pending', icon: 'fa-clock' },
    ongoing: { label: '进行中', className: 'ongoing', icon: 'fa-spinner' },
    done: { label: '已完成', className: 'done', icon: 'fa-check-circle' }
};

// 应用状态
let currentFilter = 'all';   // 'all' | 'active' | 'leave'
let searchQuery = '';
let studentsCache = [];      // 学生列表（含 college_name / major_name）
let collegesCache = [];      // 学院列表（含 major_count / student_count）
let majorsCache = [];        // 专业全量列表（含 college_name）
let affairsCache = [];       // 事务列表（统一响应 {code, message, data}）
let affairFilter = 'all';    // 'all' | 'pending' | 'ongoing' | 'done'
let affairQuery = '';
let affairType = '';

// DOM 元素 —— 事务视图
const affairTbody = document.getElementById('affairTableBody');
const affairEmpty = document.getElementById('affairEmpty');
const affairEmptyText = document.getElementById('affairEmptyText');
const affairTotalEl = document.getElementById('affairTotalCount');
const affairPendingEl = document.getElementById('affairPendingCount');
const affairOngoingEl = document.getElementById('affairOngoingCount');
const affairDoneEl = document.getElementById('affairDoneCount');
const affairSearchInput = document.getElementById('affairSearchInput');
const affairTypeFilter = document.getElementById('affairTypeFilter');
const affairFilterGroup = document.getElementById('affairFilterGroup');
const addAffairBtn = document.getElementById('addAffairBtn');

// DOM 元素 —— 事务模态框
const affairModal = document.getElementById('affairModal');
const affairModalTitle = document.getElementById('affairModalTitle');
const affairForm = document.getElementById('affairForm');
const affairIdInput = document.getElementById('affairId');
const affairTitleInput = document.getElementById('affairTitleInput');
const affairTypeSelect = document.getElementById('affairTypeSelect');
const affairStatusSelect = document.getElementById('affairStatusSelect');
const affairDescInput = document.getElementById('affairDescInput');
const affairFormError = document.getElementById('affairFormError');

// DOM 元素 —— 学生视图
const tbody = document.getElementById('studentTableBody');
const studentEmpty = document.getElementById('studentEmpty');
const studentEmptyText = document.getElementById('studentEmptyText');
const totalCountEl = document.getElementById('totalCount');
const activeCountEl = document.getElementById('activeCount');
const leaveCountEl = document.getElementById('leaveCount');
const searchInput = document.getElementById('searchInput');
const filterGroup = document.getElementById('filterGroup');
const addStudentBtn = document.getElementById('addStudentBtn');

// DOM 元素 —— 学院视图
const collegeTbody = document.getElementById('collegeTableBody');
const collegeEmpty = document.getElementById('collegeEmpty');
const addCollegeBtn = document.getElementById('addCollegeBtn');

// DOM 元素 —— 专业视图
const majorTbody = document.getElementById('majorTableBody');
const majorEmpty = document.getElementById('majorEmpty');
const addMajorBtn = document.getElementById('addMajorBtn');
const majorCollegeFilter = document.getElementById('majorCollegeFilter');

// DOM 元素 —— 学生模态框
const studentModal = document.getElementById('studentModal');
const studentModalTitle = document.getElementById('studentModalTitle');
const studentForm = document.getElementById('studentForm');
const studentIdInput = document.getElementById('studentId');
const nameInput = document.getElementById('nameInput');
const emailInput = document.getElementById('emailInput');
const collegeSelect = document.getElementById('collegeSelect');
const majorSelect = document.getElementById('majorSelect');
const statusSelect = document.getElementById('statusSelect');
const studentFormError = document.getElementById('studentFormError');

// DOM 元素 —— 学院模态框
const collegeModal = document.getElementById('collegeModal');
const collegeModalTitle = document.getElementById('collegeModalTitle');
const collegeForm = document.getElementById('collegeForm');
const collegeIdInput = document.getElementById('collegeId');
const collegeNameInput = document.getElementById('collegeNameInput');
const collegeFormError = document.getElementById('collegeFormError');

// DOM 元素 —— 专业模态框
const majorModal = document.getElementById('majorModal');
const majorModalTitle = document.getElementById('majorModalTitle');
const majorForm = document.getElementById('majorForm');
const majorIdInput = document.getElementById('majorId');
const majorNameInput = document.getElementById('majorNameInput');
const majorCollegeSelect = document.getElementById('majorCollegeSelect');
const majorFormError = document.getElementById('majorFormError');

// ---------- 通用工具 ----------
function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
}

function showError(el, msg) {
    el.textContent = msg;
    el.style.display = 'block';
}

function clearError(el) {
    el.style.display = 'none';
    el.textContent = '';
}

async function api(method, url, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
        const err = new Error(data.error || '请求失败');
        err.status = res.status;
        throw err;
    }
    return data;
}

// 事务接口专用：遵循统一响应 {code, message, data}，DELETE 返回 204 无响应体
async function affairApi(method, url, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
        opts.headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok || (data.code !== undefined && data.code !== 0)) {
        const err = new Error(data.message || data.error || '请求失败');
        err.status = res.status;
        throw err;
    }
    return data;
}

function openModal(maskEl) {
    maskEl.classList.add('show');
}

function closeModal(maskEl) {
    maskEl.classList.remove('show');
}

// ---------- 班级事务（/api/affairs：GET / POST / PUT / DELETE） ----------
async function fetchAffairs() {
    const params = new URLSearchParams();
    if (affairQuery.trim()) params.set('search', affairQuery.trim());
    if (affairType) params.set('type', affairType);
    if (affairFilter !== 'all') params.set('status', affairFilter);
    return affairApi('GET', '/api/affairs?' + params.toString());
}

function renderAffairs(rows, stats) {
    if (rows.length === 0) {
        affairTbody.innerHTML = '';
        affairEmpty.style.display = 'block';
        affairEmptyText.textContent = (affairQuery || affairType || affairFilter !== 'all')
            ? '没有找到匹配的事务记录'
            : '还没有事务，点击右上角「新增事务」';
    } else {
        affairEmpty.style.display = 'none';
        affairTbody.innerHTML = rows.map(a => {
            const st = affairStatusMap[a.status] || affairStatusMap.pending;
            return `
                <tr data-id="${a.id}">
                    <td>
                        <span class="entity-name"><i class="fas fa-clipboard-list"></i> ${escapeHtml(a.title)}</span>
                        ${a.description ? `<div class="affair-desc">${escapeHtml(a.description)}</div>` : ''}
                    </td>
                    <td><span class="type-tag">${escapeHtml(a.type || '其他')}</span></td>
                    <td style="text-align:center;">
                        <span class="status-badge ${st.className}"><i class="fas ${st.icon}"></i> ${st.label}</span>
                    </td>
                    <td>${escapeHtml(a.publisher_name || '—')}</td>
                    <td>${escapeHtml(a.created_at || '—')}</td>
                    <td style="text-align: center;">
                        <button class="action-btn edit" data-id="${a.id}" title="编辑"><i class="fas fa-pen"></i></button>
                        <button class="action-btn delete" data-id="${a.id}" title="删除"><i class="fas fa-trash-alt"></i></button>
                    </td>
                </tr>
            `;
        }).join('');
    }
    if (stats) {
        affairTotalEl.textContent = stats.total;
        affairPendingEl.textContent = stats.pending;
        affairOngoingEl.textContent = stats.ongoing;
        affairDoneEl.textContent = stats.done;
    }
}

async function loadAffairs() {
    try {
        const res = await fetchAffairs();
        affairsCache = res.data || [];
        renderAffairs(affairsCache, res.stats);
    } catch (err) {
        affairTbody.innerHTML = '';
        affairEmpty.style.display = 'block';
        affairEmptyText.textContent = '加载失败：' + err.message;
    }
}

function updateAffairFilterButtons() {
    document.querySelectorAll('#affairFilterGroup .filter-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.filter === affairFilter);
    });
}

function openAffairModal(affair = null) {
    clearError(affairFormError);
    if (affair) {
        affairModalTitle.textContent = '编辑事务';
        affairIdInput.value = affair.id;
        affairTitleInput.value = affair.title;
        affairTypeSelect.value = affair.type || '其他';
        affairStatusSelect.value = affair.status || 'pending';
        affairDescInput.value = affair.description || '';
    } else {
        affairModalTitle.textContent = '新增事务';
        affairIdInput.value = '';
        affairTitleInput.value = '';
        affairTypeSelect.value = '通知';
        affairStatusSelect.value = 'pending';
        affairDescInput.value = '';
    }
    openModal(affairModal);
    affairTitleInput.focus();
}

async function handleAffairSubmit(e) {
    e.preventDefault();
    clearError(affairFormError);
    const title = affairTitleInput.value.trim();
    const id = affairIdInput.value;
    if (!title) return showError(affairFormError, '事务标题不能为空');
    const payload = {
        title,
        description: affairDescInput.value.trim(),
        type: affairTypeSelect.value,
        status: affairStatusSelect.value
    };
    try {
        const url = id ? `/api/affairs/${id}` : '/api/affairs';
        await affairApi(id ? 'PUT' : 'POST', url, payload);
        closeModal(affairModal);
        await loadAffairs();
    } catch (err) {
        showError(affairFormError, err.message);
    }
}

async function deleteAffair(id, title) {
    if (!confirm(`确定要删除事务 "${title}" 吗？`)) return;
    try {
        await affairApi('DELETE', `/api/affairs/${id}`);
        await loadAffairs();
    } catch (err) {
        alert(err.message);
    }
}

// ---------- 学院下拉框填充 ----------
function fillCollegeSelect(selectEl, selectedId, withPlaceholder) {
    const opts = collegesCache
        .map(c => `<option value="${c.id}" ${String(c.id) === String(selectedId) ? 'selected' : ''}>${escapeHtml(c.name)}</option>`)
        .join('');
    selectEl.innerHTML = (withPlaceholder ? '<option value="">请选择学院</option>' : '') + opts;
}

function fillMajorSelect(selectEl, collegeId, selectedId, withPlaceholder) {
    const majors = collegeId
        ? majorsCache.filter(m => String(m.college_id) === String(collegeId))
        : [];
    const opts = majors
        .map(m => `<option value="${m.id}" ${String(m.id) === String(selectedId) ? 'selected' : ''}>${escapeHtml(m.name)}</option>`)
        .join('');
    selectEl.innerHTML = (withPlaceholder ? '<option value="">请选择专业</option>' : '') + opts;
}

// 同步「专业管理」视图的学院筛选框 + 专业模态框的学院下拉
function syncCollegeDropdowns() {
    const opts = collegesCache
        .map(c => `<option value="${c.id}">${escapeHtml(c.name)}</option>`)
        .join('');

    const prevFilter = majorCollegeFilter.value;
    majorCollegeFilter.innerHTML = '<option value="">全部学院</option>' + opts;
    if (collegesCache.some(c => String(c.id) === prevFilter)) {
        majorCollegeFilter.value = prevFilter;
    }
    majorCollegeSelect.innerHTML = '<option value="">请选择学院</option>' + opts;
}

// ---------- 学生 ----------
async function fetchStudents() {
    const params = new URLSearchParams();
    if (searchQuery.trim()) params.set('search', searchQuery.trim());
    if (currentFilter !== 'all') params.set('status', currentFilter);
    return api('GET', '/api/students?' + params.toString());
}

function renderStudents(students, stats) {
    if (students.length === 0) {
        tbody.innerHTML = '';
        studentEmpty.style.display = 'block';
        studentEmptyText.textContent = (searchQuery || currentFilter !== 'all')
            ? '没有找到匹配的学生记录'
            : '还没有学生，点击右上角「添加学生」';
    } else {
        studentEmpty.style.display = 'none';
        tbody.innerHTML = students.map(s => {
            const status = statusMap[s.status] || statusMap.active;
            const initial = (s.name || '?').charAt(0).toUpperCase();
            return `
                <tr data-id="${escapeHtml(s.id)}">
                    <td>
                        <div class="student-info">
                            <div class="avatar">${escapeHtml(initial)}</div>
                            <span class="student-name">${escapeHtml(s.name)}</span>
                        </div>
                    </td>
                    <td>${escapeHtml(s.id)}</td>
                    <td>${escapeHtml(s.college_name || '—')}</td>
                    <td>${escapeHtml(s.major_name || '—')}</td>
                    <td>
                        <span class="status-badge ${status.className}">
                            <i class="fas ${status.icon}"></i> ${status.label}
                        </span>
                    </td>
                    <td class="email-cell">${escapeHtml(s.email || '')}</td>
                    <td style="text-align: center;">
                        <button class="action-btn edit" data-id="${escapeHtml(s.id)}" title="编辑"><i class="fas fa-pen"></i></button>
                        <button class="action-btn delete" data-id="${escapeHtml(s.id)}" title="删除"><i class="fas fa-trash-alt"></i></button>
                    </td>
                </tr>
            `;
        }).join('');
    }

    totalCountEl.textContent = stats.total;
    activeCountEl.textContent = stats.active;
    leaveCountEl.textContent = stats.leave;
}

async function loadStudents() {
    try {
        const { data, stats } = await fetchStudents();
        studentsCache = data;
        renderStudents(data, stats);
    } catch (err) {
        studentEmpty.style.display = 'block';
        studentEmptyText.textContent = '加载失败，请确认后端已启动';
        tbody.innerHTML = '';
    }
}

function openStudentModal(student = null) {
    clearError(studentFormError);
    fillCollegeSelect(collegeSelect, student ? student.college_id : null, true);

    if (student) {
        studentModalTitle.textContent = '编辑学生';
        studentIdInput.value = student.id;
        nameInput.value = student.name;
        emailInput.value = student.email || '';
        statusSelect.value = student.status || 'active';
        fillMajorSelect(majorSelect, student.college_id, student.major_id, true);
    } else {
        studentModalTitle.textContent = '添加学生';
        studentIdInput.value = '';
        nameInput.value = '';
        emailInput.value = '';
        statusSelect.value = 'active';
        fillMajorSelect(majorSelect, null, null, true);
    }
    openModal(studentModal);
    nameInput.focus();
}

async function handleStudentSubmit(e) {
    e.preventDefault();
    clearError(studentFormError);

    const name = nameInput.value.trim();
    const email = emailInput.value.trim();
    const status = statusSelect.value;
    const collegeId = collegeSelect.value ? Number(collegeSelect.value) : null;
    const majorId = majorSelect.value ? Number(majorSelect.value) : null;
    const id = studentIdInput.value;

    if (!name) return showError(studentFormError, '姓名不能为空');
    if (!email) return showError(studentFormError, '邮箱不能为空');
    if (!email.includes('@') || !email.includes('.')) return showError(studentFormError, '请输入有效的邮箱地址');
    if (!collegeId) return showError(studentFormError, '请选择学院');
    if (!majorId) return showError(studentFormError, '请选择专业');

    try {
        const url = id ? `/api/students/${encodeURIComponent(id)}` : '/api/students';
        await api(id ? 'PUT' : 'POST', url, { name, email, status, college_id: collegeId, major_id: majorId });
        closeModal(studentModal);
        if (!id) {
            currentFilter = 'all';
            searchQuery = '';
            searchInput.value = '';
            updateFilterButtons();
        }
        await loadStudents();
    } catch (err) {
        showError(studentFormError, err.message);
    }
}

async function deleteStudent(id, name) {
    if (!confirm(`确定要删除学生 "${name}" 吗？`)) return;
    try {
        await api('DELETE', `/api/students/${encodeURIComponent(id)}`);
        await loadStudents();
    } catch (err) {
        alert(err.message);
    }
}

// ---------- 学院 ----------
function renderColleges() {
    if (collegesCache.length === 0) {
        collegeTbody.innerHTML = '';
        collegeEmpty.style.display = 'block';
    } else {
        collegeEmpty.style.display = 'none';
        collegeTbody.innerHTML = collegesCache.map(c => `
            <tr data-id="${c.id}">
                <td><span class="entity-name"><i class="fas fa-university"></i> ${escapeHtml(c.name)}</span></td>
                <td style="text-align:center;">${c.major_count}</td>
                <td style="text-align:center;">${c.student_count}</td>
                <td style="text-align: center;">
                    <button class="action-btn edit" data-id="${c.id}" title="编辑"><i class="fas fa-pen"></i></button>
                    <button class="action-btn delete" data-id="${c.id}" title="删除"><i class="fas fa-trash-alt"></i></button>
                </td>
            </tr>
        `).join('');
    }
}

async function loadColleges() {
    try {
        const { data } = await api('GET', '/api/colleges');
        collegesCache = data;
        renderColleges();
        syncCollegeDropdowns();
    } catch (err) {
        collegeEmpty.style.display = 'block';
        collegeTbody.innerHTML = '';
    }
}

function openCollegeModal(college = null) {
    clearError(collegeFormError);
    if (college) {
        collegeModalTitle.textContent = '编辑学院';
        collegeIdInput.value = college.id;
        collegeNameInput.value = college.name;
    } else {
        collegeModalTitle.textContent = '添加学院';
        collegeIdInput.value = '';
        collegeNameInput.value = '';
    }
    openModal(collegeModal);
    collegeNameInput.focus();
}

async function handleCollegeSubmit(e) {
    e.preventDefault();
    clearError(collegeFormError);
    const name = collegeNameInput.value.trim();
    const id = collegeIdInput.value;
    if (!name) return showError(collegeFormError, '学院名称不能为空');
    try {
        const url = id ? `/api/colleges/${id}` : '/api/colleges';
        await api(id ? 'PUT' : 'POST', url, { name });
        closeModal(collegeModal);
        await reloadStructure();
    } catch (err) {
        showError(collegeFormError, err.message);
    }
}

async function deleteCollege(id, name) {
    if (!confirm(`确定要删除学院 "${name}" 吗？`)) return;
    try {
        await api('DELETE', `/api/colleges/${id}`);
        await reloadStructure();
    } catch (err) {
        alert(err.message);
    }
}

// ---------- 专业 ----------
function renderMajors() {
    const cid = majorCollegeFilter.value;
    const majors = cid ? majorsCache.filter(m => String(m.college_id) === cid) : majorsCache;

    if (majors.length === 0) {
        majorTbody.innerHTML = '';
        majorEmpty.style.display = 'block';
    } else {
        majorEmpty.style.display = 'none';
        majorTbody.innerHTML = majors.map(m => `
            <tr data-id="${m.id}">
                <td><span class="entity-name"><i class="fas fa-graduation-cap"></i> ${escapeHtml(m.name)}</span></td>
                <td>${escapeHtml(m.college_name || '—')}</td>
                <td style="text-align:center;">${m.student_count}</td>
                <td style="text-align: center;">
                    <button class="action-btn edit" data-id="${m.id}" title="编辑"><i class="fas fa-pen"></i></button>
                    <button class="action-btn delete" data-id="${m.id}" title="删除"><i class="fas fa-trash-alt"></i></button>
                </td>
            </tr>
        `).join('');
    }
}

async function loadMajors() {
    try {
        const { data } = await api('GET', '/api/majors');
        majorsCache = data;
        renderMajors();
    } catch (err) {
        majorEmpty.style.display = 'block';
        majorTbody.innerHTML = '';
    }
}

function openMajorModal(major = null) {
    clearError(majorFormError);
    fillCollegeSelect(majorCollegeSelect, major ? major.college_id : null, true);
    if (major) {
        majorModalTitle.textContent = '编辑专业';
        majorIdInput.value = major.id;
        majorNameInput.value = major.name;
    } else {
        majorModalTitle.textContent = '添加专业';
        majorIdInput.value = '';
        majorNameInput.value = '';
    }
    openModal(majorModal);
    majorNameInput.focus();
}

async function handleMajorSubmit(e) {
    e.preventDefault();
    clearError(majorFormError);
    const name = majorNameInput.value.trim();
    const collegeId = majorCollegeSelect.value ? Number(majorCollegeSelect.value) : null;
    const id = majorIdInput.value;
    if (!name) return showError(majorFormError, '专业名称不能为空');
    if (!collegeId) return showError(majorFormError, '请选择所属学院');
    try {
        const url = id ? `/api/majors/${id}` : '/api/majors';
        await api(id ? 'PUT' : 'POST', url, { name, college_id: collegeId });
        closeModal(majorModal);
        await reloadStructure();
    } catch (err) {
        showError(majorFormError, err.message);
    }
}

async function deleteMajor(id, name) {
    if (!confirm(`确定要删除专业 "${name}" 吗？`)) return;
    try {
        await api('DELETE', `/api/majors/${id}`);
        await reloadStructure();
    } catch (err) {
        alert(err.message);
    }
}

// 学院/专业结构变化后，刷新学院、专业、学生三处数据（级联的计数与名称会变）
async function reloadStructure() {
    await Promise.all([loadColleges(), loadMajors(), loadStudents()]);
}

// ---------- 导航切换 ----------
function switchTab(view) {
    document.querySelectorAll('.nav-tab').forEach(t => {
        t.classList.toggle('active', t.dataset.view === view);
    });
    document.querySelectorAll('.view').forEach(v => {
        v.hidden = v.id !== 'view-' + view;
    });
    if (view === 'affairs') loadAffairs();
    else if (view === 'students') loadStudents();
    else if (view === 'colleges') loadColleges();
    else if (view === 'majors') loadMajors();
}

// ---------- 筛选按钮 ----------
function updateFilterButtons() {
    document.querySelectorAll('#filterGroup .filter-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.filter === currentFilter);
    });
}

// ---------- 事件绑定 ----------
function bindEvents() {
    // 导航
    document.querySelectorAll('.nav-tab').forEach(tab => {
        tab.addEventListener('click', () => switchTab(tab.dataset.view));
    });

    // 事务：搜索（防抖）/ 类型筛选 / 状态筛选
    let affairDebounceTimer;
    affairSearchInput.addEventListener('input', (e) => {
        clearTimeout(affairDebounceTimer);
        affairDebounceTimer = setTimeout(() => {
            affairQuery = e.target.value;
            loadAffairs();
        }, 250);
    });
    affairTypeFilter.addEventListener('change', (e) => {
        affairType = e.target.value;
        loadAffairs();
    });
    affairFilterGroup.addEventListener('click', (e) => {
        const btn = e.target.closest('.filter-btn');
        if (!btn || btn.dataset.filter === affairFilter) return;
        affairFilter = btn.dataset.filter;
        updateAffairFilterButtons();
        loadAffairs();
    });
    affairTbody.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.action-btn.edit');
        const delBtn = e.target.closest('.action-btn.delete');
        if (editBtn) {
            const a = affairsCache.find(x => String(x.id) === String(editBtn.dataset.id));
            if (a) openAffairModal(a);
        } else if (delBtn) {
            const a = affairsCache.find(x => String(x.id) === String(delBtn.dataset.id));
            deleteAffair(delBtn.dataset.id, a ? a.title : delBtn.dataset.id);
        }
    });

    // 学生：搜索（防抖）
    let debounceTimer;
    searchInput.addEventListener('input', (e) => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => {
            searchQuery = e.target.value;
            loadStudents();
        }, 250);
    });

    // 学生：状态筛选
    filterGroup.addEventListener('click', (e) => {
        const btn = e.target.closest('.filter-btn');
        if (!btn || btn.dataset.filter === currentFilter) return;
        currentFilter = btn.dataset.filter;
        updateFilterButtons();
        loadStudents();
    });

    // 添加按钮
    addAffairBtn.addEventListener('click', () => openAffairModal());
    addStudentBtn.addEventListener('click', () => openStudentModal());
    addCollegeBtn.addEventListener('click', () => openCollegeModal());
    addMajorBtn.addEventListener('click', () => openMajorModal());

    // 学生表格：编辑/删除（事件委托）
    tbody.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.action-btn.edit');
        const delBtn = e.target.closest('.action-btn.delete');
        if (editBtn) {
            const s = studentsCache.find(x => String(x.id) === String(editBtn.dataset.id));
            if (s) openStudentModal(s);
        } else if (delBtn) {
            const s = studentsCache.find(x => String(x.id) === String(delBtn.dataset.id));
            deleteStudent(delBtn.dataset.id, s ? s.name : delBtn.dataset.id);
        }
    });

    // 学院表格：编辑/删除
    collegeTbody.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.action-btn.edit');
        const delBtn = e.target.closest('.action-btn.delete');
        if (editBtn) {
            const c = collegesCache.find(x => String(x.id) === String(editBtn.dataset.id));
            if (c) openCollegeModal(c);
        } else if (delBtn) {
            const c = collegesCache.find(x => String(x.id) === String(delBtn.dataset.id));
            deleteCollege(delBtn.dataset.id, c ? c.name : delBtn.dataset.id);
        }
    });

    // 专业表格：编辑/删除
    majorTbody.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.action-btn.edit');
        const delBtn = e.target.closest('.action-btn.delete');
        if (editBtn) {
            const m = majorsCache.find(x => String(x.id) === String(editBtn.dataset.id));
            if (m) openMajorModal(m);
        } else if (delBtn) {
            const m = majorsCache.find(x => String(x.id) === String(delBtn.dataset.id));
            deleteMajor(delBtn.dataset.id, m ? m.name : delBtn.dataset.id);
        }
    });

    // 专业视图：学院筛选
    majorCollegeFilter.addEventListener('change', renderMajors);

    // 学生表单：学院变化 -> 联动专业下拉
    collegeSelect.addEventListener('change', () => {
        fillMajorSelect(majorSelect, collegeSelect.value || null, null, true);
    });

    // 表单提交
    affairForm.addEventListener('submit', handleAffairSubmit);
    studentForm.addEventListener('submit', handleStudentSubmit);
    collegeForm.addEventListener('submit', handleCollegeSubmit);
    majorForm.addEventListener('submit', handleMajorSubmit);

    // 模态框关闭（关闭按钮 / 取消按钮 / 点遮罩 / Esc）
    document.querySelectorAll('[data-close]').forEach(btn => {
        btn.addEventListener('click', () => closeModal(document.getElementById(btn.dataset.close)));
    });
    document.querySelectorAll('.modal-mask').forEach(mask => {
        mask.addEventListener('click', (e) => {
            if (e.target === mask) closeModal(mask);
        });
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            document.querySelectorAll('.modal-mask').forEach(m => closeModal(m));
        }
    });
}

// ---------- 启动 ----------
async function init() {
    bindEvents();
    await Promise.all([loadAffairs(), loadColleges(), loadMajors(), loadStudents()]);
}

init();
