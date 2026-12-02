(() => {
  const root = document.documentElement;
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } },
  };

  function toast(msg, error) {
    const box = document.getElementById('toasts');
    if (!box || !window.bootstrap) return;
    const el = document.createElement('div');
    el.className = `toast align-items-center border-0 text-bg-${error ? 'danger' : 'dark'}`;
    el.setAttribute('role', 'status');
    el.innerHTML = '<div class="d-flex"><div class="toast-body"></div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button></div>';
    el.querySelector('.toast-body').textContent = msg;
    box.appendChild(el);
    new bootstrap.Toast(el, { delay: 2500 }).show();
    el.addEventListener('hidden.bs.toast', () => el.remove());
  }
  window.pmToast = toast;

  // dark mode
  const themeBtn = document.getElementById('themeToggle');
  const setIcon = () => {
    if (themeBtn) themeBtn.innerHTML = root.dataset.bsTheme === 'dark' ? '<i class="bi bi-sun"></i>' : '<i class="bi bi-moon-stars"></i>';
  };
  setIcon();
  themeBtn?.addEventListener('click', () => {
    const next = root.dataset.bsTheme === 'dark' ? 'light' : 'dark';
    root.dataset.bsTheme = next;
    store.set('pm-theme', next);
    setIcon();
  });

  // mobile sidebar
  const sidebar = document.getElementById('sidebar');
  document.getElementById('sidebarToggle')?.addEventListener('click', e => { e.stopPropagation(); sidebar.classList.toggle('show'); });
  document.addEventListener('click', e => {
    if (sidebar?.classList.contains('show') && !sidebar.contains(e.target)) sidebar.classList.remove('show');
  });

  // open the tab named in the URL hash (#board, #milestones ...)
  if (/^#\w+$/.test(location.hash) && window.bootstrap) {
    const tab = document.querySelector(`[data-bs-target="${location.hash}"]`);
    if (tab) bootstrap.Tab.getOrCreateInstance(tab).show();
  }
  document.querySelectorAll('[data-bs-toggle="pill"]').forEach(b =>
    b.addEventListener('shown.bs.tab', e => history.replaceState(null, '', e.target.dataset.bsTarget)));

  // kanban drag and drop
  const csrf = () => document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
  const lists = document.querySelectorAll('.kanban-list');
  const refresh = () => lists.forEach(l => {
    l.classList.toggle('is-empty', !l.children.length);
    const count = l.parentElement.querySelector('[data-count]');
    if (count) count.textContent = l.children.length;
  });
  refresh();
  if (window.Sortable) {
    lists.forEach(list => new Sortable(list, {
      group: 'kanban', animation: 160, ghostClass: 'sortable-ghost', dragClass: 'sortable-drag',
      onAdd: async e => {
        refresh();
        try {
          const res = await fetch(e.item.dataset.url, {
            method: 'POST',
            headers: { 'X-CSRFToken': csrf(), 'X-Requested-With': 'XMLHttpRequest' },
            body: new URLSearchParams({ status: e.to.dataset.status }),
          });
          if (!res.ok) throw new Error(res.status);
          const data = await res.json();
          document.querySelectorAll('[data-progress-bar]').forEach(b => { b.style.width = data.progress + '%'; });
          document.querySelectorAll('[data-progress-text]').forEach(b => { b.textContent = data.progress + '%'; });
          document.querySelectorAll('[data-done-count]').forEach(b => { b.textContent = data.done; });
          toast('Moved to ' + data.status_display);
        } catch (err) {
          e.from.insertBefore(e.item, e.from.children[e.oldIndex] || null);
          refresh();
          toast('Could not update the task. Please try again.', true);
        }
      },
    }));
  }
})();
