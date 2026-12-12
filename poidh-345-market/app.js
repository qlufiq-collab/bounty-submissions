import { CHAINS, SOURCE_URL } from './config.js';
import * as chain from './chain.js';

const $ = (id) => document.getElementById(id);
const state = { account: null, provider: null, items: [], owned: [], scanned: false };
const metaCache = new Map();
const chainIds = Object.keys(CHAINS).map(Number);

/* ---------- helpers ---------- */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'class') node.className = v;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}
const short = (a) => `${a.slice(0, 6)}…${a.slice(-4)}`;
const same = (a, b) => Boolean(a && b) && a.toLowerCase() === b.toLowerCase();
const version = (item) => CHAINS[item.chainId].collections.find((c) => same(c.address, item.nft))?.version || '?';
const link = (chainId, kind, value, text) => el('a', { href: `${CHAINS[chainId].explorer}/${kind}/${value}`, target: '_blank', rel: 'noreferrer' }, text || short(value));

function eth(wei) {
  const whole = wei / 10n ** 18n;
  const frac = (wei % 10n ** 18n).toString().padStart(18, '0').replace(/0+$/, '');
  return `${whole}${frac ? '.' + frac : ''} ETH`;
}
function parseEth(text) {
  const m = /^(\d{0,12})(?:\.(\d{0,18}))?$/.exec(text.trim().replace(',', '.'));
  if (!m || (!m[1] && !m[2])) return null;
  const wei = BigInt(m[1] || '0') * 10n ** 18n + BigInt((m[2] || '').padEnd(18, '0'));
  return wei > 0n ? wei : null;
}

let toastTimer;
function toast(text, kind = 'info', href = null) {
  const box = $('toast');
  box.replaceChildren(text, ...(href ? [' ', el('a', { href, target: '_blank', rel: 'noreferrer' }, 'View transaction')] : []));
  box.className = `toast ${kind}`;
  ($('detail').open ? $('detail') : document.body).append(box); // a modal dialog covers everything outside it
  box.hidden = false;
  clearTimeout(toastTimer);
  if (kind !== 'busy') toastTimer = setTimeout(() => { box.hidden = true; }, 7000);
}

/* ---------- metadata ---------- */
const GATEWAY = 'https://beige-impossible-dragon-883.mypinata.cloud/ipfs/';
function web(uri) {
  if (typeof uri !== 'string') return '';
  if (uri.startsWith('ipfs://')) return GATEWAY + uri.slice(7).replace(/^ipfs\//, '');
  return /^(https:\/\/|data:image\/)/.test(uri) ? uri : '';
}
async function metadata(item) {
  const key = `${item.chainId}:${item.nft}:${item.id}`;
  if (!metaCache.has(key)) {
    metaCache.set(key, (async () => {
      const meta = { name: `poidh claim #${item.id}`, description: '', media: '' };
      try {
        const uri = await chain.tokenURI(item.chainId, item.nft, item.id);
        if (uri.startsWith('data:application/json')) {
          const [head, body] = [uri.slice(0, uri.indexOf(',')), uri.slice(uri.indexOf(',') + 1)];
          Object.assign(meta, pick(JSON.parse(head.endsWith(';base64') ? atob(body) : decodeURIComponent(body))));
          return meta;
        }
        const url = web(uri);
        meta.media = url;
        const res = await fetch(url, { signal: AbortSignal.timeout(12000) });
        if (res.ok && !/^(image|video)\//.test(res.headers.get('content-type') || '')) Object.assign(meta, pick(await res.json()));
        else res.body?.cancel();
      } catch { /* the picture element still tries the address itself */ }
      return meta;
    })());
  }
  return metaCache.get(key);
}
function pick(json) {
  const out = { media: web(json?.animation_url) || web(json?.image) };
  if (typeof json?.name === 'string' && json.name.trim()) out.name = json.name.slice(0, 120);
  if (typeof json?.description === 'string') out.description = json.description.slice(0, 2000);
  return out;
}
function picture(url, alt) {
  const fallback = () => el('div', { class: 'noimage' }, 'No preview');
  if (!url) return fallback();
  const img = el('img', { src: url, alt, loading: 'lazy', referrerpolicy: 'no-referrer' });
  img.addEventListener('error', () => {
    const video = el('video', { src: url, muted: '', playsinline: '', controls: '', preload: 'metadata', 'aria-label': alt });
    video.addEventListener('error', () => video.replaceWith(fallback()));
    img.replaceWith(video);
  });
  return img;
}

/* ---------- cards ---------- */
function card(item, label, action) {
  const media = el('div', { class: 'media skeleton' });
  const title = el('h3', {}, `#${item.id}`);
  const open = el('button', { type: 'button', class: 'open', onclick: () => detail(item) }, media, title);
  const node = el('li', { class: 'card' }, open,
    el('p', { class: 'badge' }, `${CHAINS[item.chainId].name} ${version(item)}`),
    el('p', { class: 'price' }, label),
    el('button', { type: 'button', class: 'btn', onclick: () => detail(item) }, action));
  metadata(item).then((meta) => {
    item.name = meta.name;
    title.textContent = meta.name;
    media.classList.remove('skeleton');
    media.replaceChildren(picture(meta.media, meta.name));
  });
  return node;
}

function renderListings() {
  const [c, v, sort, q] = [$('fChain').value, $('fVersion').value, $('fSort').value, $('fSearch').value.trim().toLowerCase()];
  const rows = state.items.filter((i) => (!c || i.chainId === Number(c)) && (!v || version(i) === v)
    && (!q || String(i.id) === q.replace('#', '') || (i.name || '').toLowerCase().includes(q)));
  const by = { low: (a, b) => (a.price < b.price ? -1 : a.price > b.price ? 1 : 0), high: (a, b) => by.low(b, a), id: (a, b) => (a.id < b.id ? -1 : 1) };
  rows.sort(by[sort]);
  $('listings').replaceChildren(...rows.map((i) => card(i, eth(i.price), same(i.seller, state.account) ? 'Your listing' : 'View and buy')));
  if (!rows.length) $('listings').append(el('li', { class: 'empty' }, state.items.length ? 'Nothing matches these filters.' : 'Nothing is listed yet. List the first one from “My NFTs”.'));
}

async function loadListings() {
  $('listings').setAttribute('aria-busy', 'true');
  const failed = [];
  const results = await Promise.all(chainIds.map((id) => chain.listings(id).catch(() => { failed.push(CHAINS[id].name); return []; })));
  state.items = results.flat();
  $('statListed').textContent = String(state.items.length);
  $('browseNote').textContent = failed.length ? `Could not reach ${failed.join(' and ')} just now. Reload to try again.` : '';
  $('listings').setAttribute('aria-busy', 'false');
  renderListings();
}

/* ---------- my NFTs ---------- */
function renderOwned() {
  const mine = state.items.filter((i) => same(i.seller, state.account));
  const cards = [...mine.map((i) => card(i, `Listed for ${eth(i.price)}`, 'Manage listing')),
    ...state.owned.map((i) => card(i, 'In your wallet', 'Sell'))];
  $('owned').replaceChildren(...cards);
}

async function loadOwned() {
  if (!state.account) return;
  const account = state.account;
  const bar = $('scan');
  bar.hidden = false;
  bar.value = 0;
  $('mineNote').textContent = 'Reading your NFTs from the three chains…';
  const progress = {};
  const failed = [];
  const results = await Promise.all(chainIds.map((id) => chain.owned(id, account, (p) => {
    progress[id] = p;
    bar.value = chainIds.reduce((sum, k) => sum + (progress[k] || 0), 0) / chainIds.length;
  }).catch(() => { failed.push(CHAINS[id].name); return []; })));
  if (account !== state.account) return;
  bar.hidden = true;
  state.owned = results.flat();
  state.scanned = true;
  const listed = state.items.filter((i) => same(i.seller, account)).length;
  $('mineNote').textContent = failed.length ? `Could not scan ${failed.join(' and ')}. Reopen this tab to retry.`
    : `${state.owned.length} in your wallet, ${listed} listed.`;
  if (failed.length) state.scanned = false;
  renderOwned();
}

/* ---------- detail dialog ---------- */
let openItem = null;
async function detail(item) {
  openItem = item;
  const dialog = $('detail');
  const meta = await metadata(item);
  if (openItem !== item) return;
  const listed = item.price !== undefined;
  const mine = listed && same(item.seller, state.account);
  $('dTitle').textContent = meta.name;
  $('dBadge').textContent = `${CHAINS[item.chainId].name} · poidh ${version(item)} · token #${item.id}`;
  $('dDesc').textContent = meta.description;
  $('dMedia').replaceChildren(picture(meta.media, meta.name));
  const facts = [['Collection', link(item.chainId, 'address', item.nft)]];
  if (listed) facts.push(['Price', eth(item.price)], ['Seller', mine ? 'You' : link(item.chainId, 'address', item.seller)]);
  const royaltyCell = el('span', {}, '…');
  facts.push(['Royalty', royaltyCell]);
  $('dFacts').replaceChildren(...facts.flatMap(([k, v]) => [el('dt', {}, k), el('dd', {}, v)]));
  chain.royalty(item.chainId, item.nft, item.id, listed ? item.price : 10n ** 18n)
    .then((r) => { royaltyCell.textContent = !r.amount ? 'None on this collection' : listed ? `${eth(r.amount)} to ${short(r.receiver)}` : `${Number(r.amount) / 1e16}% to ${short(r.receiver)}`; })
    .catch(() => { royaltyCell.textContent = 'Could not read it'; });

  $('dForm').hidden = listed || !state.account;
  $('price').value = '';
  $('split').textContent = '';
  const actions = $('dActions');
  actions.replaceChildren();
  const add = (text, fn, primary = true) => {
    const b = el('button', { type: 'button', class: primary ? 'btn' : 'btn ghost' }, text);
    b.addEventListener('click', () => fn(b));
    actions.append(b);
    return b;
  };
  if (listed && mine) add('Cancel listing', (b) => act(b, chain.tx.cancel(item.chainId, item.nft, item.id), 'Listing cancelled. The NFT is back in your wallet.'), false);
  else if (listed && !state.account) add('Connect wallet to buy', connect);
  else if (listed) add(`Buy for ${eth(item.price)}`, async (b) => {
    const now = await chain.listingOf(item.chainId, item.nft, item.id);
    if (now.price !== item.price || !same(now.seller, item.seller)) { toast('This listing just changed. Check the new price.', 'bad'); dialog.close(); loadListings(); return; }
    await act(b, chain.tx.buy(item.chainId, item.nft, item.id, item.price), 'Bought. The NFT is in your wallet.');
  });
  else if (state.account) await sellActions(item, add);
  else add('Connect wallet', connect);
  if (!dialog.open) dialog.showModal();
}

async function sellActions(item, add) {
  let approved = await chain.isApproved(item.chainId, item.nft, item.id, state.account).catch(() => false);
  const approve = add(approved ? 'Approved ✓' : '1. Approve this NFT', async (b) => {
    if (await act(b, chain.tx.approve(item.chainId, item.nft, item.id), 'Approved. Now list it.', false)) {
      b.textContent = 'Approved ✓';
      b.disabled = true;
      list.disabled = false;
    }
  }, false);
  const list = add('2. List for sale', async (b) => {
    const price = parseEth($('price').value);
    if (!price) { toast('Enter a price above zero, for example 0.05.', 'bad'); $('price').focus(); return; }
    await act(b, chain.tx.list(item.chainId, item.nft, item.id, price), 'Listed. It is now visible to buyers.');
  });
  approve.disabled = approved;
  list.disabled = !approved;
  $('price').oninput = async () => {
    const price = parseEth($('price').value);
    if (!price) { $('split').textContent = ''; return; }
    const r = await chain.royalty(item.chainId, item.nft, item.id, price).catch(() => null);
    if (r && parseEth($('price').value) === price) $('split').textContent = `You receive ${eth(price - r.amount)}${r.amount ? `, royalty ${eth(r.amount)}` : ''}. No market fee.`;
  };
}

async function act(button, request, done, reload = true) {
  if (!state.account) { await connect(); return false; }
  const before = button.disabled;
  button.disabled = true;
  let hash = null;
  try {
    toast(`Confirm on ${CHAINS[request.chainId].name} in your wallet…`, 'busy');
    hash = await chain.send(state.provider, state.account, request, (h) => {
      toast('Sent. Waiting for the chain…', 'busy', `${CHAINS[request.chainId].explorer}/tx/${h}`);
    });
    toast(done, 'good', `${CHAINS[request.chainId].explorer}/tx/${hash}`);
    if (reload) {
      $('detail').close();
      await loadListings();
      renderBalances();
      if (state.scanned) await loadOwned();
    }
    return true;
  } catch (e) {
    toast(chain.explain(e), 'bad');
    button.disabled = before;
    return false;
  }
}

/* ---------- balance ---------- */
async function renderBalances() {
  const box = $('balances');
  if (!state.account) { box.replaceChildren(el('p', { class: 'empty' }, 'Connect a wallet to see what it can withdraw.')); return; }
  const rows = await Promise.all(chainIds.map(async (id) => {
    const amount = await chain.proceeds(id, state.account).catch(() => null);
    const button = el('button', { type: 'button', class: 'btn' }, 'Withdraw');
    button.disabled = !amount;
    button.addEventListener('click', () => act(button, chain.tx.withdraw(id), 'Withdrawn to your wallet.'));
    return el('div', { class: 'balance' }, el('h3', {}, CHAINS[id].name), el('p', { class: 'price' }, amount === null ? 'unavailable' : eth(amount)), button);
  }));
  box.replaceChildren(...rows);
}

async function lookup() {
  const address = $('lookup').value.trim();
  const out = $('lookupOut');
  if (!/^0x[0-9a-fA-F]{40}$/.test(address)) { out.textContent = 'That is not an address.'; return; }
  out.textContent = 'Checking…';
  const rows = await Promise.all(chainIds.map(async (id) => {
    const amount = await chain.proceeds(id, address).catch(() => null);
    return el('li', {}, `${CHAINS[id].name}: ${amount === null ? 'unavailable' : eth(amount)}`);
  }));
  out.replaceChildren(el('ul', {}, ...rows), el('p', {}, 'A Safe withdraws by sending a transaction to the market contract below with value 0 and data 0x3ccfd60b (withdraw()).'));
}

/* ---------- wallet and tabs ---------- */
function setAccount(account) {
  state.account = account || null;
  state.owned = [];
  state.scanned = false;
  $('connect').textContent = state.account ? short(state.account) : 'Connect wallet';
  $('owned').replaceChildren();
  $('mineNote').textContent = state.account ? '' : 'Connect a wallet to see the poidh NFTs it holds.';
  renderListings();
  renderBalances();
  if (state.account && !$('mine').hidden) loadOwned();
}

async function use(wallet) {
  try {
    const [account] = await wallet.provider.request({ method: 'eth_requestAccounts' });
    if (state.provider !== wallet.provider) {
      state.provider = wallet.provider;
      wallet.provider.on?.('accountsChanged', (a) => setAccount(a[0]));
    }
    $('detail').close();
    setAccount(account);
  } catch (e) { toast(chain.explain(e), 'bad'); }
}

function connect() {
  const list = chain.wallets();
  if (list.length === 1) return use(list[0]);
  const page = location.host + location.pathname;
  const options = list.length
    ? list.map((w) => el('button', { type: 'button', class: 'btn', onclick: () => use(w) }, w.name))
    : [['Open in MetaMask', `https://metamask.app.link/dapp/${page}`], ['Open in Coinbase Wallet', `https://go.cb-w.com/dapp?cb_url=${encodeURIComponent(location.href)}`]]
      .map(([text, href]) => el('a', { class: 'btn', href, rel: 'noreferrer' }, text));
  openItem = null;
  $('dTitle').textContent = list.length ? 'Choose a wallet' : 'No wallet in this browser';
  $('dBadge').textContent = '';
  $('dDesc').textContent = list.length ? '' : 'On a phone, open this page inside your wallet’s browser. On a computer, install a wallet extension.';
  $('dMedia').replaceChildren();
  $('dFacts').replaceChildren();
  $('dForm').hidden = true;
  $('dActions').replaceChildren(...options);
  if (!$('detail').open) $('detail').showModal();
  return undefined;
}

const tabs = ['browse', 'mine', 'balance'];
function show(name) {
  for (const t of tabs) {
    const on = t === name;
    $(t).hidden = !on;
    $(`tab-${t}`).setAttribute('aria-selected', String(on));
    $(`tab-${t}`).tabIndex = on ? 0 : -1;
  }
  if (name === 'mine' && state.account && !state.scanned) loadOwned();
  if (name === 'balance') renderBalances();
}
tabs.forEach((t, i) => {
  $(`tab-${t}`).addEventListener('click', () => show(t));
  $(`tab-${t}`).addEventListener('keydown', (e) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!step) return;
    const next = tabs[(i + step + tabs.length) % tabs.length];
    show(next);
    $(`tab-${next}`).focus();
  });
});

/* ---------- start ---------- */
if (window.top !== window.self) {
  document.body.replaceChildren(el('p', { class: 'framed' }, 'For your safety this market does not run inside another page. Open it directly.'));
} else {
  $('connect').addEventListener('click', connect);
  $('dClose').addEventListener('click', () => $('detail').close());
  $('detail').addEventListener('close', () => document.body.append($('toast')));
  $('lookupBtn').addEventListener('click', lookup);
  for (const id of ['fChain', 'fVersion', 'fSort']) $(id).addEventListener('change', renderListings);
  $('fSearch').addEventListener('input', renderListings);
  $('source').href = SOURCE_URL;
  $('contracts').replaceChildren(...chainIds.map((id) => el('li', {}, `${CHAINS[id].name}: `,
    CHAINS[id].market ? link(id, 'address', CHAINS[id].market, CHAINS[id].market) : 'not deployed yet',
    ...(CHAINS[id].market ? [' · ', el('a', { href: `https://repo.sourcify.dev/${id}/${CHAINS[id].market}`, target: '_blank', rel: 'noreferrer' }, 'verified source')] : []))));
  $('listings').replaceChildren(...Array.from({ length: 4 }, () => el('li', { class: 'card ghostcard' }, el('div', { class: 'media skeleton' }))));
  renderBalances();
  loadListings();
}
