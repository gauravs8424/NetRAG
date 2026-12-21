const $ = (selector) => document.querySelector(selector);
const state = { busy: false, toastTimer: null };

function toast(message) {
  const node = $('#toast');
  node.textContent = message;
  node.classList.add('show');
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => node.classList.remove('show'), 3000);
}

async function api(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}

async function refreshDocuments() {
  const { documents } = await api('/api/documents');
  $('#doc-count').textContent = documents.length;
  const list = $('#documents');
  if (!documents.length) {
    list.innerHTML = '<div class="empty-docs">Your library is empty.<br>Upload a runbook to begin.</div>';
    return;
  }
  list.innerHTML = documents.map((doc) => {
    const ext = doc.filename.split('.').pop().toUpperCase().slice(0, 3);
    return `<div class="doc-item"><div class="file-icon">${escapeHtml(ext)}</div><div class="doc-info"><div class="doc-name" title="${escapeHtml(doc.filename)}">${escapeHtml(doc.filename)}</div><div class="doc-meta">${doc.chunk_count} passages</div></div><button class="delete-doc" data-delete="${doc.id}" title="Remove document" aria-label="Remove ${escapeHtml(doc.filename)}">×</button></div>`;
  }).join('');
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
}

function appendMessage(role, content) {
  const node = document.createElement('div');
  node.className = `message ${role === 'user' ? 'user-message' : ''}`;
  if (role === 'user') {
    node.innerHTML = `<div class="user-bubble">${escapeHtml(content)}</div>`;
  } else {
    node.innerHTML = `<div class="assistant-row"><div class="assistant-avatar">⌁</div><div class="assistant-body"><div class="assistant-label">NETRAG</div><div class="answer-text">${escapeHtml(content)}</div></div></div>`;
  }
  $('#messages').append(node);
  $('#welcome').hidden = true;
  node.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return node;
}

function addSources(messageNode, sources) {
  if (!sources?.length) return;
  const wrap = document.createElement('div');
  wrap.className = 'sources';
  wrap.innerHTML = `<div class="sources-title">SOURCES · ${sources.length}</div>` + sources.map((source, index) => {
    const location = source.page ? `Page ${source.page}` : source.section;
    return `<div class="source-card"><div class="source-head"><span class="source-tag">S${index + 1}</span><span>${escapeHtml(source.filename)}</span><span class="source-location">${escapeHtml(location || '')}</span><span>⌄</span></div><div class="source-body">${escapeHtml(source.content)}</div></div>`;
  }).join('');
  wrap.querySelectorAll('.source-head').forEach((head) => head.addEventListener('click', () => head.parentElement.classList.toggle('open')));
  messageNode.querySelector('.assistant-body').append(wrap);
}

async function ask(question) {
  if (!question.trim() || state.busy) return;
  state.busy = true;
  $('#send-button').disabled = true;
  appendMessage('user', question.trim());
  const pending = appendMessage('assistant', 'Searching your documentation');
  pending.querySelector('.answer-text').classList.add('loading');
  $('#question').value = '';
  resizeInput();
  try {
    const result = await api('/api/ask', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: question.trim() }),
    });
    pending.querySelector('.answer-text').classList.remove('loading');
    pending.querySelector('.answer-text').textContent = result.answer;
    addSources(pending, result.sources);
    const generated = result.mode === 'generated';
    $('#mode-pill').classList.toggle('generated', generated);
    $('#mode-pill').innerHTML = `<i></i> ${generated ? 'AI answer' : result.mode === 'no_evidence' ? 'No evidence' : 'Evidence mode'}`;
  } catch (error) {
    pending.querySelector('.answer-text').classList.remove('loading');
    pending.querySelector('.answer-text').textContent = error.message;
  } finally {
    state.busy = false;
    $('#send-button').disabled = false;
    $('#question').focus();
  }
}

async function uploadFiles(files) {
  for (const file of files) {
    const formData = new FormData();
    formData.append('file', file);
    try {
      const result = await api('/api/documents', { method: 'POST', body: formData });
      toast(result.duplicate ? `${result.filename} is already in your library` : `Added ${result.filename} · ${result.chunks} passages`);
    } catch (error) {
      toast(`${file.name}: ${error.message}`);
    }
  }
  await refreshDocuments();
  $('#file-input').value = '';
}

function resizeInput() {
  const input = $('#question');
  input.style.height = 'auto';
  input.style.height = `${Math.min(input.scrollHeight, 150)}px`;
}

$('#ask-form').addEventListener('submit', (event) => { event.preventDefault(); ask($('#question').value); });
$('#question').addEventListener('input', resizeInput);
$('#question').addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); ask($('#question').value); }
});
$('#file-input').addEventListener('change', (event) => uploadFiles(Array.from(event.target.files || [])));
$('#documents').addEventListener('click', async (event) => {
  const button = event.target.closest('[data-delete]');
  if (!button) return;
  try { await api(`/api/documents/${button.dataset.delete}`, { method: 'DELETE' }); await refreshDocuments(); toast('Document removed'); }
  catch (error) { toast(error.message); }
});
document.querySelectorAll('.suggestion').forEach((button) => button.addEventListener('click', () => { $('#question').value = button.dataset.query; ask(button.dataset.query); }));
$('#about-button').addEventListener('click', () => $('#about-dialog').showModal());
$('#close-dialog').addEventListener('click', () => $('#about-dialog').close());
$('#about-dialog').addEventListener('click', (event) => { if (event.target === event.currentTarget) event.currentTarget.close(); });

api('/api/health').then((health) => {
  $('#mode-pill').classList.toggle('generated', health.answer_mode === 'generated');
  $('#mode-pill').innerHTML = `<i></i> ${health.answer_mode === 'generated' ? 'AI answer' : 'Evidence mode'}`;
}).catch(() => {});
refreshDocuments().catch((error) => toast(error.message));
