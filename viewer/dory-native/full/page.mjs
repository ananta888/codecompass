import {exclusive, owner, resident, dmix} from './policy.mjs';

const $ = id => document.getElementById(id);
const status = document.querySelector('[role=status]');
const bar = document.querySelector('progress');
$('backend').textContent = DORY_GPU ? 'WebGPU requested · CPU recurrence required' : 'WASM CPU';
let active;

function stop(message, session = active) {
  if (!session || session !== active || session.ending) return;
  session.ending = true;
  clearTimeout(session.timer);
  session.worker?.terminate();
  session.finish?.();
  $('turn').disabled = $('stop').disabled = true;
  status.textContent = message;
}
$('stop').onclick = () => stop('Stopped. Start a fresh session when ready.');
addEventListener('pagehide', () => stop('Unloaded'));
addEventListener('pageshow', ({persisted}) => {
  if (persisted && !active) {
    $('turn').disabled = $('stop').disabled = true;
    $('setup').disabled = false;
  }
});

async function start(mode) {
  if (active) return;
  const file = ['import','file'].includes(mode) ? $('file').files[0] : undefined;
  if (file?.size !== dmix.bytes && ['import','file'].includes(mode)) {
    status.textContent = 'Select the exact pinned DMix GGUF first.';
    return;
  }
  if (mode === 'delete' && !confirm('Remove the verified DMix cache from this origin?')) return;
  const s = active = {mode, logs:[], ending:false};
  const timeout = () => stop('Timed out. Session discarded.', s);
  const arm = ms => {
    if (s.ready) s.deadline = performance.now() + ms;
    clearTimeout(s.timer);
    const timer = s.timer = setTimeout(() => { if (s.timer === timer) timeout(); }, ms);
  };
  $('setup').disabled = true;
  $('stop').disabled = false;
  $('answer').textContent = $('trace').textContent = '';
  status.textContent = 'Checking tab ownership…';
  bar.value = 0;
  $('amount').textContent = '';
  arm(600000);
  try {
    if (!isSecureContext || !crossOriginIsolated || top !== self ||
        typeof SharedArrayBuffer !== 'function' || location.origin === 'null')
      throw new Error('Requires an isolated, secure top-level origin');
    await exclusive(navigator.locks, owner, async () => {
      if (s.ending) return;
      const done = new Promise(resolve => s.finish = resolve);
      const worker = s.worker = new Worker(new URL('./worker.js', import.meta.url), {type:'module'});
      const failed = () => stop('Worker failed. No fallback.', s);
      const send = request => {
        try { worker.postMessage(request); } catch { failed(); }
      };
      worker.onerror = worker.onmessageerror = failed;
      worker.onmessage = event => {
        if (s.ending || s !== active) return;
        const {kind,data} = event.data ?? {};
        const asking = s.deadline !== undefined;
        if (asking && performance.now() >= s.deadline) return timeout();
        if ((kind === 'ready' && s.ready) || ((kind === 'text' || kind === 'result') && !asking))
          return failed();
        if (kind === 'phase') { status.textContent = data; bar.value = 0; }
        else if (kind === 'progress') {
          bar.value = data.done / data.total;
          bar.textContent = data.done + ' / ' + data.total;
          $('amount').textContent = data.total === 100 ? data.done + '%' : bar.textContent + ' bytes';
          bar.setAttribute('aria-valuetext', $('amount').textContent);
        } else if (kind === 'failed') stop(data);
        else if (kind === 'deleted') stop('Cache removed');
        else if (kind === 'text') $('answer').textContent += data;
        else if (kind === 'ready' || kind === 'result') {
          clearTimeout(s.timer);
          s.timer = s.deadline = undefined;
          s.ready = true;
          if (kind === 'result') $('trace').textContent = JSON.stringify(data);
          $('turn').disabled = false;
          status.textContent = kind === 'ready' ? 'Ready in this tab' : 'Finished · slot cleared · ' + data.backend;
        } else if (kind === 'memory' || kind === 'fixture') {
          s.logs.push(data);
          $('trace').textContent = JSON.stringify(s.logs);
          if (kind === 'fixture' && mode === 'tiny') stop('Tiny graph passed. Unloaded.');
        } else stop('Unrecognized worker response');
      };
      $('ask').onclick = () => {
        if (active !== s || s.ending || !s.ready || s.deadline !== undefined || $('turn').disabled) return;
        arm(120000);
        $('turn').disabled = true;
        $('answer').textContent = '';
        status.textContent = 'Generating locally…';
        send({kind:'ask', id:$('slot').selectedIndex});
      };
      send({kind:'start', mode, loops:Number($('loops').value), file});
      $('file').value = '';
      await done;
      await navigator.locks.request(resident, {signal:AbortSignal.timeout(2000)}, () => {});
    });
  } catch (error) {
    if (!s.ending) stop(error.message);
    else status.textContent = 'Worker cleanup unconfirmed. Retry after unload.';
  } finally {
    clearTimeout(s.timer);
    $('ask').onclick = null;
    $('stop').disabled = $('turn').disabled = true;
    $('setup').disabled = false;
    active = undefined;
  }
}
for (const [id,mode] of Object.entries({tiny:'tiny',local:'file',save:'import',cache:'cache',delete:'delete'}))
  $(id).onclick = () => start(mode);
