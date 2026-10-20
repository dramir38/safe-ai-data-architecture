(() => {
  const shell = document.getElementById('dashboardShell');
  const themeButton = document.getElementById('themeToggle');
  const toast = document.getElementById('toast');
  let toastTimer;
  function showToast(message) {
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 3200);
  }
  // Demo dashboard only: the metrics and activity shown here are sample values, not live backend data.
  let session = null;
  try { session = JSON.parse(localStorage.getItem('safeAiSession') || sessionStorage.getItem('safeAiSession') || 'null'); } catch (_) {}
  if (session && session.account) {
    document.getElementById('sidebarName').textContent = session.account;
    document.getElementById('topName').textContent = session.account;
    document.querySelector('.sidebar-bottom .user-label small').textContent = `${session.role || 'Analyst'} · ${session.environment || 'Sandbox'}`;
    document.querySelector('.account-chip small').textContent = `${session.role || 'Analyst'} · ${session.environment || 'Sandbox'}`;
  }
  const savedTheme = localStorage.getItem('safeAiDashboardTheme');
  if (savedTheme === 'dark') shell.classList.add('dark');
  function renderThemeButton() {
    const dark = shell.classList.contains('dark');
    themeButton.innerHTML = dark ? '☀ <span>Light mode</span>' : '☾ <span>Dark mode</span>';
    themeButton.setAttribute('aria-pressed', String(dark));
  }
  renderThemeButton();
  themeButton.addEventListener('click', () => {
    shell.classList.toggle('dark');
    localStorage.setItem('safeAiDashboardTheme', shell.classList.contains('dark') ? 'dark' : 'light');
    renderThemeButton();
  });
  document.getElementById('signOutBtn').addEventListener('click', () => {
    localStorage.removeItem('safeAiSession');
    sessionStorage.removeItem('safeAiSession');
    window.location.href = 'login.html';
  });
  document.getElementById('accountChip').addEventListener('click', () => showToast(`Signed in as ${session?.account || 'Omari Edwards'} · ${session?.role || 'Admin'} · ${session?.environment || 'Sandbox'}.`));
  document.querySelectorAll('[data-demo-link]').forEach(link => link.addEventListener('click', event => {
    event.preventDefault();
    showToast(`${link.dataset.demoLink[0].toUpperCase() + link.dataset.demoLink.slice(1)} management is a future feature; this dashboard currently uses sample data.`);
  }));
  document.getElementById('rangeSelect').addEventListener('change', event => {
    const range = Number(event.target.value);
    const chart = document.getElementById('requestChart');
    const labels = document.getElementById('xLabels');
    if (range === 7) {
      chart.innerHTML = '<defs><linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7052e8" stop-opacity=".28"/><stop offset="100%" stop-color="#7052e8" stop-opacity="0"/></linearGradient></defs><path class="chart-area-fill" d="M0,175 L90,115 L180,145 L270,82 L360,102 L450,58 L540,76 L640,25 L640,220 L0,220 Z"/><path class="chart-line" d="M0,175 L90,115 L180,145 L270,82 L360,102 L450,58 L540,76 L640,25"/><g class="chart-points"><circle cx="0" cy="175" r="4"/><circle cx="90" cy="115" r="4"/><circle cx="180" cy="145" r="4"/><circle cx="270" cy="82" r="4"/><circle cx="360" cy="102" r="4"/><circle cx="450" cy="58" r="4"/><circle cx="540" cy="76" r="4"/><circle cx="640" cy="25" r="4"/></g>';
      labels.innerHTML = '<span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span><span>Sat</span><span>Sun</span>';
    } else {
      const points = range === 14 ? [[0,175],[50,145],[100,155],[150,95],[200,120],[250,75],[300,110],[350,62],[400,92],[450,50],[500,80],[550,43],[600,58],[640,20]] : [[0,180],[45,150],[90,170],[135,120],[180,140],[225,90],[270,115],[315,72],[360,105],[405,65],[450,90],[495,48],[540,75],[585,40],[640,18]];
      const line = points.map((p,i)=>`${i?'L':'M'}${p[0]},${p[1]}`).join(' ');
      const area = `${line} L640,220 L0,220 Z`;
      chart.innerHTML = `<defs><linearGradient id="chartFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7052e8" stop-opacity=".28"/><stop offset="100%" stop-color="#7052e8" stop-opacity="0"/></linearGradient></defs><path class="chart-area-fill" d="${area}"/><path class="chart-line" d="${line}"/><g class="chart-points">${points.filter((_,i)=>i%2===0||i===points.length-1).map(p=>`<circle cx="${p[0]}" cy="${p[1]}" r="4"/>`).join('')}</g>`;
      labels.innerHTML = range === 14 ? '<span>Week 1</span><span>Day 3</span><span>Day 5</span><span>Day 7</span><span>Week 2</span><span>Day 11</span><span>Day 14</span>' : '<span>Week 1</span><span>Week 2</span><span>Week 3</span><span>Week 4</span><span>Day 25</span><span>Day 28</span><span>Day 30</span>';
    }
    showToast(`Showing sample request activity for the last ${range} days.`);
  });
  const logsNav = document.getElementById('logsNav');
  logsNav.addEventListener('click', event => { event.preventDefault(); showToast('The logs screen has not been added yet.'); });
})();
