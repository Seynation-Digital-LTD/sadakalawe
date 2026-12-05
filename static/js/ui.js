/* Sadakalawe UI kit — branded popups instead of the browser's plain alert / confirm boxes.
 *
 *   ui.alert('Message', {title, type})            → Promise (resolves when closed)
 *   ui.confirm('Message', {title, okText, danger}) → Promise<boolean>
 *   ui.toast('Saved', 'success')                   → small note in the corner, fades by itself
 *
 * In templates, ask before a form posts or a button submits with:
 *   <form data-confirm="Delete this expense?" data-danger> … </form>
 *   <button data-confirm="Reject this trade-in?" data-confirm-ok="Reject" data-danger> … </button>
 * Optional: data-confirm-title="…", data-confirm-ok="…".
 */
(function () {
  const ICONS = {
    info:    'bi-info-circle-fill',
    success: 'bi-check-circle-fill',
    warning: 'bi-exclamation-triangle-fill',
    danger:  'bi-trash3-fill',
    error:   'bi-x-octagon-fill',
    question:'bi-question-circle-fill',
  };

  function esc(s) {
    return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  let host = null;
  function ensureHost() {
    if (host) return host;
    host = document.createElement('div');
    host.className = 'modal fade ui-modal';
    host.tabIndex = -1;
    host.setAttribute('aria-hidden', 'true');
    host.innerHTML = `
      <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content">
          <div class="ui-modal__body">
            <div class="ui-modal__icon"><i class="bi"></i></div>
            <h5 class="ui-modal__title"></h5>
            <div class="ui-modal__msg"></div>
          </div>
          <div class="ui-modal__actions">
            <button type="button" class="btn btn-light ui-cancel">Cancel</button>
            <button type="button" class="btn btn-primary ui-ok">OK</button>
          </div>
        </div>
      </div>`;
    document.body.appendChild(host);
    return host;
  }

  // One popup at a time; a second call waits for the first to close.
  let queue = Promise.resolve();

  function show({ message, title, type = 'info', okText = 'OK', cancelText = null }) {
    const run = () => new Promise(resolve => {
      const el = ensureHost();
      const tone = type === 'danger' || type === 'error' ? 'danger'
                 : type === 'warning' ? 'warning'
                 : type === 'success' ? 'success'
                 : type === 'question' ? 'primary' : 'info';
      el.dataset.tone = tone;
      el.querySelector('.ui-modal__icon i').className = 'bi ' + (ICONS[type] || ICONS.info);
      el.querySelector('.ui-modal__title').textContent = title || '';
      el.querySelector('.ui-modal__title').style.display = title ? '' : 'none';
      el.querySelector('.ui-modal__msg').innerHTML = esc(message).replace(/\n/g, '<br>');
      const ok = el.querySelector('.ui-ok'), cancel = el.querySelector('.ui-cancel');
      ok.textContent = okText;
      ok.className = 'btn ui-ok ' + (tone === 'danger' ? 'btn-danger' : 'btn-primary');
      cancel.textContent = cancelText || 'Cancel';
      cancel.style.display = cancelText ? '' : 'none';

      const modal = bootstrap.Modal.getOrCreateInstance(el, { backdrop: cancelText ? true : 'static' });
      let answer = false;
      const onOk = () => { answer = true; modal.hide(); };
      const onCancel = () => { answer = false; modal.hide(); };
      const onShown = () => ok.focus();
      const onHidden = () => {
        ok.removeEventListener('click', onOk);
        cancel.removeEventListener('click', onCancel);
        el.removeEventListener('shown.bs.modal', onShown);
        el.removeEventListener('hidden.bs.modal', onHidden);
        resolve(answer);
      };
      ok.addEventListener('click', onOk);
      cancel.addEventListener('click', onCancel);
      el.addEventListener('shown.bs.modal', onShown);
      el.addEventListener('hidden.bs.modal', onHidden);
      modal.show();
    });
    const p = queue.then(run, run);
    queue = p.catch(() => {});
    return p;
  }

  const ui = {
    alert(message, opts = {}) {
      return show({ message, title: opts.title, type: opts.type || 'info', okText: opts.okText || 'OK' });
    },
    confirm(message, opts = {}) {
      return show({
        message,
        title: opts.title || (opts.danger ? 'Are you sure?' : 'Please confirm'),
        type: opts.danger ? 'danger' : (opts.type || 'question'),
        okText: opts.okText || (opts.danger ? 'Yes, delete' : 'Yes, continue'),
        cancelText: opts.cancelText || 'Cancel',
      });
    },
    toast(message, type = 'success', ms = 4000) {
      let stack = document.getElementById('ui-toasts');
      if (!stack) {
        stack = document.createElement('div');
        stack.id = 'ui-toasts';
        stack.setAttribute('aria-live', 'polite');
        document.body.appendChild(stack);
      }
      const t = document.createElement('div');
      t.className = 'ui-toast ui-toast--' + type;
      t.innerHTML = `<i class="bi ${ICONS[type] || ICONS.info}"></i><span>${esc(message)}</span>` +
                    `<button type="button" aria-label="Close">&times;</button>`;
      const close = () => { t.classList.add('ui-toast--out'); setTimeout(() => t.remove(), 250); };
      t.querySelector('button').addEventListener('click', close);
      stack.appendChild(t);
      if (ms) setTimeout(close, ms);
    },
    /** For onsubmit handlers: `onsubmit="return ui.confirmSubmit(this, 'Sure?')"`. */
    confirmSubmit(form, message, opts = {}) {
      ui.confirm(message, opts).then(yes => { if (yes) HTMLFormElement.prototype.submit.call(form); });
      return false;
    },
  };
  window.ui = ui;

  // Any leftover alert() call gets the branded popup too.
  window.alert = msg => { ui.alert(String(msg ?? '')); };

  function optsFrom(el) {
    const danger = el.hasAttribute('data-danger');
    return {
      title: el.dataset.confirmTitle,
      okText: el.dataset.confirmOk,
      danger,
    };
  }

  // <button data-confirm> — ask first, then submit with that same button (keeps its name/value).
  document.addEventListener('click', e => {
    const btn = e.target.closest('button[data-confirm], a[data-confirm], input[type=submit][data-confirm]');
    if (!btn) return;
    e.preventDefault();
    e.stopPropagation();
    ui.confirm(btn.dataset.confirm, optsFrom(btn)).then(yes => {
      if (!yes) return;
      if (btn.tagName === 'A') { window.location.href = btn.href; return; }
      const form = btn.form;
      if (!form) return;
      if (form.requestSubmit) { form.requestSubmit(btn); return; }
      if (btn.name) {   // old browsers: carry the button's name/value by hand
        const h = document.createElement('input');
        h.type = 'hidden'; h.name = btn.name; h.value = btn.value;
        form.appendChild(h);
      }
      form.submit();
    });
  }, true);

  // <form data-confirm> — ask before it posts.
  document.addEventListener('submit', e => {
    const form = e.target;
    if (!form.matches || !form.matches('form[data-confirm]')) return;
    if (form.dataset.confirmed) { delete form.dataset.confirmed; return; }
    e.preventDefault();
    const submitter = e.submitter;
    ui.confirm(form.dataset.confirm, optsFrom(form)).then(yes => {
      if (!yes) return;
      form.dataset.confirmed = '1';
      if (form.requestSubmit) form.requestSubmit(submitter || undefined); else form.submit();
    });
  }, true);

  // Flash messages: success / info become toasts that fade; warnings and errors stay on the page.
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.flash-msg[data-toast]').forEach(el => {
      ui.toast(el.textContent.trim(), el.dataset.toast);
      el.remove();
    });
  });
})();

/* Phones: label every cell of a plain list table with its column name, so CSS can show
   each row as a card instead of a table you must scroll sideways. Tables whose rows don't
   line up with the header (merged cells, forms) are left as they are. */
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('table.data-table:not(.no-stack)').forEach(tbl => {
    const heads = [...tbl.querySelectorAll('thead th')].map(th => th.textContent.trim());
    if (!heads.length) return;
    const rows = [...tbl.querySelectorAll('tbody tr')];
    const fits = rows.every(tr => {
      const cells = tr.children;
      if (cells.length === 1 && cells[0].colSpan > 1) return true;   // "No records" row
      return cells.length === heads.length && [...cells].every(td => td.colSpan === 1);
    });
    if (!fits) return;
    rows.forEach(tr => [...tr.children].forEach((td, i) => {
      if (td.colSpan > 1) { td.dataset.label = ''; return; }
      td.dataset.label = heads[i] || '';
      // Keep everything in a cell together (name + badge, several buttons) on the right side.
      const wrap = document.createElement('div');
      wrap.className = 'ui-cell';
      while (td.firstChild) wrap.appendChild(td.firstChild);
      td.appendChild(wrap);
    }));
    tbl.classList.add('ui-stack');
  });
});
