const $ = id => document.getElementById(id);
const inputControls = ['analyze', 'sample', 'resume-file', 'resume', 'linkedin-file', 'linkedin-text', 'job', 'mode', 'job-url', 'load-job', 'save-resume'];
const buttonLabels = {analyze: 'Analyze my resume', 'load-job': 'Import job'};
const setBusy = (busy, activeButton = '', busyLabel = '') => {
  for (const id of inputControls) $(id).disabled = busy;
  $('review-form').setAttribute('aria-busy', String(busy));
  for (const [id, label] of Object.entries(buttonLabels)) {
    $(id).textContent = busy && id === activeButton ? busyLabel : label;
  }
};
const setFeedback = (id, text, state = 'info') => {
  $(id).textContent = text;
  $(id).dataset.state = state;
};
let chat = null;
let lastReview = null;
let reviewingDraft = false;
let proposedRewrite = null;

function clearRewrite() {
  proposedRewrite = null;
  $('inline-rewrite').hidden = true;
  $('rewrite-original').textContent = '';
  $('rewrite-text').value = '';
  $('rewrite-explanation').textContent = '';
}

function resetChat() {
  clearRewrite();
  $('review-chat').hidden = true;
  $('chat-history').replaceChildren();
  $('chat-question').value = '';
  $('chat-question').disabled = false;
  $('chat-send').disabled = false;
  setFeedback('chat-status', '');
  chat = null;
}

function resetReview() {
  $('results').hidden = true;
  $('revision-panel').hidden = true;
  $('edit-reviewed-resume').hidden = false;
  $('edit-reviewed-resume').setAttribute('aria-expanded', 'false');
  $('revision-text').value = '';
  $('revision-suggestions').replaceChildren();
  setFeedback('revision-status', '');
  lastReview = null;
  resetChat();
}

function reviewError(response, data, fallback) {
  const wait = response.status === 429 ? Number(response.headers.get('Retry-After')) : 0;
  return new Error(wait > 0
    ? `AI limit reached. Try again in about ${Math.ceil(wait / 60)} min.`
    : (data.error || fallback));
}

async function requestRewrite(suggestion) {
  const current = chat;
  if (!current || current.pending || reviewingDraft) return;
  const draft = $('revision-text');
  const original = draft.value;
  const selection = original.slice(draft.selectionStart, draft.selectionEnd);
  const prefix = selection.match(/^[^\S\r\n]*(?:(?:[-*•]|\d+[.)])[^\S\r\n]+)?/)[0];
  const excerpt = selection.slice(prefix.length).trimEnd();
  if (!excerpt || excerpt.length > 700 || /[\r\n]/.test(excerpt)) {
    setFeedback('revision-status', 'Select one bullet in your draft before asking for a rewrite.', 'error');
    draft.focus();
    return;
  }
  const start = draft.selectionStart + prefix.length;
  const end = start + excerpt.length;
  clearRewrite();
  current.pending = true;
  setFeedback('revision-status', 'Drafting a rewrite…', 'loading');
  try {
    const response = await fetch('/api/follow-up', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...current.context, question: suggestion.slice(0, 1000), rewrite_excerpt: excerpt})
    });
    const data = await response.json();
    if (!response.ok) throw reviewError(response, data, 'Could not draft a rewrite.');
    if (current !== chat || $('results').hidden) return;
    if (original !== draft.value) {
      setFeedback('revision-status', 'Your draft changed. Select the current bullet to request a new rewrite.', 'error');
      return;
    }
    proposedRewrite = {original, start, end};
    $('rewrite-original').textContent = excerpt;
    $('rewrite-text').value = data.rewrite;
    $('rewrite-explanation').textContent = data.explanation;
    $('inline-rewrite').hidden = false;
    setFeedback('revision-status', '');
    $('rewrite-text').focus();
  } catch (error) {
    if (current === chat) setFeedback('revision-status', error.message || 'Could not draft a rewrite.', 'error');
  } finally {
    current.pending = false;
  }
}

$('rewrite-dismiss').onclick = () => {
  clearRewrite();
  $('revision-text').focus();
};

$('rewrite-apply').onclick = () => {
  if (!proposedRewrite || reviewingDraft) return;
  const {original, start, end} = proposedRewrite;
  const draft = $('revision-text');
  const rewrite = $('rewrite-text').value.trim();
  if (draft.value !== original || !rewrite || original.length - (end - start) + rewrite.length > 20000) {
    setFeedback('revision-status', 'Check the rewrite and select the current bullet if your draft changed.', 'error');
    return;
  }
  draft.setRangeText(rewrite, start, end, 'select');
  clearRewrite();
  draft.focus();
  setFeedback('revision-status', 'Rewrite applied to your draft.', 'success');
};

for (const id of ['chat-first-edit', 'chat-rewrite']) {
  $(id).onclick = () => {
    if ($('chat-question').disabled) return;
    $('chat-question').value = $(id).textContent;
    $('chat-question').focus();
  };
}

$('chat-form').onsubmit = async event => {
  event.preventDefault();
  const current = chat;
  const question = $('chat-question').value.trim();
  if (!current || $('results').hidden || current.pending || reviewingDraft) return;
  if (!question) {
    setFeedback('chat-status', 'Enter a question about your review.', 'error');
    return;
  }
  current.pending = true;
  $('chat-send').disabled = true;
  $('chat-question').disabled = true;
  setFeedback('chat-status', 'Getting an answer…', 'loading');
  try {
    const response = await fetch('/api/follow-up', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...current.context, history: current.history.slice(-4), question})
    });
    const data = await response.json();
    if (!response.ok) throw reviewError(response, data, 'Could not get an answer. Try again.');
    if (current !== chat || $('results').hidden) return;
    current.history.push({question, answer: data.answer});
    $('chat-history').replaceChildren(...current.history.flatMap(turn => [
      ['You', turn.question, 'chat-message chat-question'],
      ['ResumeIQ', turn.answer, 'chat-message']
    ].map(([speaker, text, className]) => {
      const message = document.createElement('p');
      message.className = className;
      message.textContent = speaker + ': ' + text;
      return message;
    })));
    $('chat-question').value = '';
    setFeedback('chat-status', '');
  } catch (error) {
    if (current === chat) setFeedback('chat-status', error.message || 'Could not get an answer.', 'error');
  } finally {
    if (current === chat) {
      current.pending = false;
      $('chat-send').disabled = false;
      $('chat-question').disabled = false;
      if (!$('results').hidden) $('chat-question').focus();
    }
  }
};

async function uploadDocument(fileId, textId, statusId, pdfOnly = false) {
  const file = $(fileId).files[0];
  if (!file) return;
  const validExtension = pdfOnly ? /\.pdf$/i : /\.(pdf|docx)$/i;
  if (!validExtension.test(file.name) || !file.size || file.size > 5 * 1024 * 1024) {
    setFeedback(statusId, pdfOnly ? 'Choose a non-empty LinkedIn profile PDF up to 5 MB.' : 'Choose a non-empty PDF or Word .docx file up to 5 MB.', 'error');
    $(fileId).value = '';
    return;
  }
  resetReview();
  setBusy(true);
  setFeedback(statusId, 'Reading your document…', 'loading');
  try {
    const response = await fetch('/api/extract', {method: 'POST', headers: {'Content-Type': 'application/octet-stream', 'X-Filename': encodeURIComponent(file.name)}, body: file});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not read the document.');
    $(textId).value = data.text;
    if (textId === 'resume') $('resume-editor').open = true;
    setFeedback(statusId, 'Text extracted. Review it below before analyzing. The file was not saved.', 'success');
  } catch (error) {
    setFeedback(statusId, error.message + ' Your previous text has been kept.', 'error');
  } finally {
    setBusy(false);
    $(fileId).value = '';
  }
}
// Expose the required field before browser validation focuses it.
$('resume').addEventListener('invalid', () => { $('resume-editor').open = true; });
$('resume-file').onchange = () => uploadDocument('resume-file', 'resume', 'upload-status');
$('linkedin-file').onchange = () => uploadDocument('linkedin-file', 'linkedin-text', 'linkedin-status', true);
$('load-job').onclick = async () => {
  const url = $('job-url').value.trim();
  if (!url || !$('job-url').checkValidity()) {
    setFeedback('job-link-status', 'Enter a valid http:// or https:// job-posting link.', 'error');
    $('job-url').setAttribute('aria-invalid', 'true');
    return;
  }
  resetReview();
  $('job-url').setAttribute('aria-invalid', 'false');
  setBusy(true, 'load-job', 'Importing…');
  setFeedback('job-link-status', 'Loading the job description…', 'loading');
  try {
    const response = await fetch('/api/job-description', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url})});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not import this posting. Paste its text instead.');
    $('job').value = data.text;
    setFeedback('job-link-status', 'Job text imported. Review it below before analyzing.', 'success');
  } catch (error) {
    setFeedback('job-link-status', error.message + ' Your previous job description has been kept.', 'error');
  } finally { setBusy(false); }
};
$('sample').onclick = () => {
  $('resume-editor').open = true;
  $('resume').value = 'FICTIONAL DEMO — Alex Chen, NYU Stern MBA candidate.\nProduct analyst at ExampleCo, 2022–2025. Used SQL to analyze onboarding drop-off. Partnered with design and engineering to test a simpler signup flow, increasing activation from 40% to 47%. Interviewed 12 customers and presented findings to product leadership. Led weekly cross-functional project updates.';
  $('job').value = 'FICTIONAL DEMO — Associate Product Manager. Own product roadmap prioritization, define success metrics, and collaborate with engineering and design. Use SQL and customer research to identify opportunities. Experience with A/B testing, stakeholder communication, and competitive analysis preferred.';
  $('linkedin-text').value = 'FICTIONAL DEMO — Alex Chen. At ExampleCo, created a competitive analysis comparing onboarding at five competing products and presented findings to product leadership to inform roadmap prioritization.';
  $('linkedin-status').textContent = '';
  $('job-url').value = '';
  $('job-url').setAttribute('aria-invalid', 'false');
  $('job-link-status').textContent = '';
  resetReview();
  setFeedback('status', 'Fictional resume, job description, and optional LinkedIn text loaded. Review the inputs, then analyze.');
};
fetch('/api/status').then(r => r.json()).then(data => {
  $('configuration').textContent = data.ai_configured ? 'API key is configured. Provider access is verified only when an analysis succeeds.' : 'AI setup needed: add a valid OPENROUTER_API_KEY to .env and restart. You can explicitly choose Non-AI keyword comparison now.';
}).catch(() => { $('configuration').textContent = 'Cannot reach the local server. Start it with python3 server.py.'; });
async function analyze(inputs) {
  const response = await fetch('/api/analyze', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(inputs) });
  const data = await response.json();
  if (!response.ok) throw reviewError(response, data, 'Analysis failed. Try again.');
  return data;
}

function showReview(inputs, data) {
  const preferred = data.result.preferred_missing_evidence;
  const hasRequirementBreakdown = Array.isArray(preferred);
  const suggestions = data.result.improvements;
  const clarification = 'Which project best shows the work this role asks for? Add what you did and any outcome you can verify, then run the review again.';
  $('missing-evidence-title').textContent = hasRequirementBreakdown ? 'Missing required evidence' : 'Missing evidence';
  $('preferred-evidence-card').hidden = !hasRequirementBreakdown;
  const evidence = {
    strengths: data.result.strengths,
    missing_evidence: data.result.missing_evidence.length ? data.result.missing_evidence : ['No required evidence gaps identified.'],
    preferred_missing_evidence: preferred?.length ? preferred : ['No preferred evidence gaps identified.'],
    improvements: suggestions.length ? suggestions : [clarification],
  };
  for (const [field, items] of Object.entries(evidence)) {
    $(field).replaceChildren(...items.map(text => { const item = document.createElement('li'); item.textContent = text; return item; }));
  }
  const opportunities = data.result.linkedin_opportunities;
  $('linkedin-results').hidden = !Array.isArray(opportunities);
  $('linkedin-opportunities').replaceChildren();
  if (Array.isArray(opportunities)) {
    const items = opportunities.length ? opportunities : ['No additional job-relevant LinkedIn evidence was identified beyond your resume.'];
    $('linkedin-opportunities').replaceChildren(...items.map(text => { const item = document.createElement('li'); item.textContent = text; return item; }));
  }
  $('result-label').textContent = data.label;
  resetChat();
  if (inputs.mode === 'ai') {
    chat = {context: {...inputs, review: data.result}, history: [], pending: false};
    $('review-chat').hidden = false;
  }
  lastReview = inputs;
  $('revision-text').value = inputs.resume;
  $('revision-help').hidden = !chat || !suggestions.length;
  $('revision-suggestions').replaceChildren(...(suggestions.length ? suggestions : [clarification]).map(suggestion => {
    const item = document.createElement('li');
    const advice = document.createElement('span');
    advice.textContent = suggestion;
    item.replaceChildren(advice);
    if (chat && suggestions.length) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'secondary';
      button.textContent = 'Help me rewrite this';
      button.onclick = () => requestRewrite(suggestion);
      item.replaceChildren(advice, button);
    }
    return item;
  }));
  $('results').hidden = false;
}

$('review-form').onsubmit = async event => {
  event.preventDefault();
  resetReview();
  const inputs = {resume: $('resume').value, job_description: $('job').value, mode: $('mode').value, linkedin_text: $('linkedin-text').value};
  setBusy(true, 'analyze', 'Analyzing…');
  setFeedback('status', 'Review in progress. AI requests may take up to 60 seconds.', 'loading');
  try {
    showReview(inputs, await analyze(inputs));
    setFeedback('status', 'Review complete. Your suggestions are below.', 'success');
  } catch (error) { setFeedback('status', error.message || 'Cannot reach the server. Check that it is running.', 'error'); }
  finally { setBusy(false); }
};

$('edit-reviewed-resume').onclick = () => {
  $('revision-panel').hidden = false;
  $('edit-reviewed-resume').setAttribute('aria-expanded', 'true');
  $('revision-text').focus();
};

$('revision-form').onsubmit = async event => {
  event.preventDefault();
  if (!lastReview || $('results').hidden || reviewingDraft) return;
  if (chat?.pending) {
    setFeedback('revision-status', 'Wait for the current answer before reviewing the draft.');
    return;
  }
  const resume = $('revision-text').value;
  if (resume.trim().length < 30 || resume.length > 20000) {
    setFeedback('revision-status', 'Enter 30–20,000 characters before reviewing.', 'error');
    return;
  }
  const inputs = {...lastReview, resume};
  reviewingDraft = true;
  setBusy(true);
  $('revision-text').disabled = true;
  $('revision-submit').disabled = true;
  setFeedback('revision-status', 'Reviewing your revised resume…', 'loading');
  try {
    showReview(inputs, await analyze(inputs));
    $('resume').value = resume;
    $('resume-editor').open = true;
    setFeedback('revision-status', 'Review updated. Your draft is now in the workspace.', 'success');
  } catch (error) {
    setFeedback('revision-status', (error.message || 'Could not review the revision.') + ' Your draft is still here.', 'error');
  } finally {
    reviewingDraft = false;
    $('revision-text').disabled = false;
    $('revision-submit').disabled = false;
    setBusy(false);
  }
};
