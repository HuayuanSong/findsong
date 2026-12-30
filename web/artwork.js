// Use only the artwork of this Spotify release. Never guess from a song title.
const coverCache = new Map();
let retryAfter = 0;

async function spotifyCover(id) {
  const track = 'https://open.spotify.com/track/' + id;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 6000);
  try {
    const response = await fetch('https://open.spotify.com/oembed?url=' + encodeURIComponent(track), {
      signal: controller.signal, credentials: 'omit', referrerPolicy: 'no-referrer'
    });
    if (response.status === 429) {
      retryAfter = Date.now() + 1000 * (Number(response.headers.get('Retry-After')) || 60);
    }
    if (!response.ok) return null;
    const data = await response.json();
    if (data.iframe_url && new URL(data.iframe_url).pathname !== '/embed/track/' + id) return null;
    return data.thumbnail_url;
  } finally {
    clearTimeout(timeout);
  }
}

function coverUrl(id) {
  if (coverCache.has(id)) return coverCache.get(id);
  if (!/^[a-zA-Z0-9]{22}$/.test(id) || Date.now() < retryAfter) return null;
  const pending = spotifyCover(id).catch(() => null);
  if (coverCache.size >= 300) coverCache.delete(coverCache.keys().next().value);
  coverCache.set(id, pending);
  pending.then(url => {
    if (!url && coverCache.get(id) === pending) coverCache.delete(id);
  });
  return pending;
}

async function showCover(placeholder) {
  const url = placeholder.dataset.image || await coverUrl(placeholder.dataset.track);
  if (!placeholder.isConnected || !url || !url.startsWith('https://')) return;
  const image = new Image();
  image.alt = '';
  image.referrerPolicy = 'no-referrer';
  image.onload = () => placeholder.replaceChildren(image);
  image.src = url;
}

// Only resolve visible rows, with a small buffer for scrolling.
const waiting = new Set();
let fetching = 0;
function loadCovers() {
  for (const element of waiting) {
    if (fetching >= 4) break;
    waiting.delete(element);
    if (!element.isConnected) continue;
    observer.unobserve(element);
    element.removeAttribute('data-pending');
    fetching++;
    showCover(element).finally(() => {
      fetching--;
      loadCovers();
    });
  }
}
const observer = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (entry.isIntersecting) waiting.add(entry.target);
    else waiting.delete(entry.target);
  }
  loadCovers();
}, {root:document.getElementById('viewport'), rootMargin:'120px 0px'});

let refresh;
function sleeve(track) {
  const holder = document.createElement('span');
  holder.className = 'sleeve';
  holder.setAttribute('aria-hidden', 'true');
  holder.innerHTML = icon('note');
  holder.dataset.track = track.id;
  if (track.image) holder.dataset.image = track.image;
  holder.dataset.pending = '';
  // Drop observers for discarded search results after a render.
  cancelAnimationFrame(refresh);
  refresh = requestAnimationFrame(() => {
    observer.disconnect();
    waiting.clear();
    document.querySelectorAll('.sleeve[data-pending]').forEach(node => observer.observe(node));
  });
  return holder;
}
