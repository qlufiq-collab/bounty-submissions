// Minimal JSON-RPC, ABI and wallet code for exactly the calls this app makes. No libraries.
import { CHAINS, MULTICALL } from './config.js';

const SEL = {
  list: '0xdda342bb', cancel: '0x98590ef9', buy: '0xcce7ec13', withdraw: '0x3ccfd60b', proceeds: '0x35adde54',
  getListings: '0xc4b04518', listingCount: '0xa9b07c26', ownerOf: '0x6352211e', balanceOf: '0x70a08231',
  tokenOfOwnerByIndex: '0x2f745c59', tokenURI: '0xc87b56dd', approve: '0x095ea7b3', getApproved: '0x081812fc',
  isApprovedForAll: '0xe985e9c5', royaltyInfo: '0x2a55205a', claimCounter: '0x4efa8f17', aggregate3: '0x82ad56cb',
};
const REVERTS = {
  '0x665c1c57': 'This listing is gone (sold or cancelled).', '0x5ec82351': 'Only the seller can cancel.',
  '0xf7760f25': 'The price changed. Reload the listing and check it again.', '0x59dc379f': 'This wallet does not own that token.',
  '0x4dfba023': 'The price must be above zero.', '0x90a2caf2': 'This collection is not supported.',
  '0xd0d04f60': 'Nothing to withdraw on this chain.', '0x3b1ab104': 'This wallet cannot receive ETH directly.',
  '0xb5dfd9e5': 'Re-entrant call blocked.',
};

const word = (hex) => hex.padStart(64, '0');
const aAddr = (a) => word(a.slice(2).toLowerCase());
const aUint = (n) => word(BigInt(n).toString(16));
const words = (hex) => (hex || '0x').slice(2).match(/.{64}/g) || [];
const toBig = (w) => BigInt('0x' + (w || '0'));
const toAddr = (w) => '0x' + (w || '').slice(24);
const same = (a, b) => a.toLowerCase() === b.toLowerCase();

export async function rpc(chainId, method, params) {
  let last = new Error('no RPC endpoint');
  for (const url of CHAINS[chainId].rpc) {
    try {
      const res = await fetch(url, {
        method: 'POST', headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }), signal: AbortSignal.timeout(20000),
      });
      const json = await res.json();
      if (!json.error) return json.result;
      const err = new Error(json.error.message || 'RPC error');
      err.data = typeof json.error.data === 'string' ? json.error.data : json.error.data?.data;
      if (err.data) throw Object.assign(err, { revert: true });
      last = err;
    } catch (e) {
      if (e.revert) throw e;
      last = e;
    }
  }
  throw last;
}

export function explain(err) {
  if (err?.code === 4001) return 'You rejected the request in your wallet.';
  const data = err?.data?.data || err?.data?.originalError?.data || (typeof err?.data === 'string' ? err.data : '');
  if (REVERTS[data.slice(0, 10)]) return REVERTS[data.slice(0, 10)];
  return String(err?.message || err).split('\n')[0].slice(0, 180);
}

const call = (chainId, to, data) => rpc(chainId, 'eth_call', [{ to, data }, 'latest']);

async function multicall(chainId, calls) {
  if (!calls.length) return [];
  const tuples = calls.map(({ to, data }) => {
    const body = data.slice(2);
    return aAddr(to) + aUint(1) + aUint(0x60) + aUint(body.length / 2) + body.padEnd(Math.ceil(body.length / 64) * 64, '0');
  });
  let offset = calls.length * 32;
  const offsets = tuples.map((t) => { const o = aUint(offset); offset += t.length / 2; return o; });
  const w = words(await call(chainId, MULTICALL, SEL.aggregate3 + aUint(0x20) + aUint(calls.length) + offsets.join('') + tuples.join('')));
  return calls.map((_, i) => {
    const start = 2 + Number(toBig(w[2 + i])) / 32;
    const at = start + Number(toBig(w[start + 1])) / 32;
    const len = Number(toBig(w[at]));
    return { ok: toBig(w[start]) === 1n, data: '0x' + w.slice(at + 1, at + 1 + Math.ceil(len / 32)).join('').slice(0, len * 2) };
  });
}

function decodeString(hex) {
  const w = words(hex);
  if (w.length < 2) return '';
  const len = Number(toBig(w[1]));
  const body = hex.slice(2 + 128, 2 + 128 + len * 2);
  return new TextDecoder().decode(Uint8Array.from(body.match(/../g) || [], (b) => parseInt(b, 16)));
}

/** Every active listing of one chain, read straight from the market contract. */
export async function listings(chainId) {
  const market = CHAINS[chainId].market;
  if (!market) return [];
  const count = Number(toBig(words(await call(chainId, market, SEL.listingCount))[0]));
  const seen = new Map();
  for (let offset = 0; offset < count; offset += 200) {
    const w = words(await call(chainId, market, SEL.getListings + aUint(offset) + aUint(200)));
    for (let i = 0, n = Number(toBig(w[1])); i < n; i += 1) {
      const b = 2 + i * 4;
      const item = { chainId, nft: toAddr(w[b]), id: toBig(w[b + 1]), seller: toAddr(w[b + 2]), price: toBig(w[b + 3]) };
      seen.set(`${item.nft}:${item.id}`, item);
    }
  }
  return [...seen.values()];
}

/** Tokens a wallet holds on one chain. v1 and v2 are enumerable; v3 is not, so ownerOf is asked for every claim id. */
export async function owned(chainId, account, onProgress = () => {}) {
  const chain = CHAINS[chainId];
  const found = [];
  for (const col of chain.collections) {
    if (col.enumerable) {
      const count = Number(toBig(words(await call(chainId, col.address, SEL.balanceOf + aAddr(account)))[0]));
      for (let from = 0; from < count; from += 200) {
        const calls = Array.from({ length: Math.min(200, count - from) }, (_, i) =>
          ({ to: col.address, data: SEL.tokenOfOwnerByIndex + aAddr(account) + aUint(from + i) }));
        for (const r of await multicall(chainId, calls)) if (r.ok) found.push({ chainId, nft: col.address, id: toBig(words(r.data)[0]) });
      }
      continue;
    }
    if (!toBig(words(await call(chainId, col.address, SEL.balanceOf + aAddr(account)))[0])) continue;
    const total = Number(toBig(words(await call(chainId, chain.poidh, SEL.claimCounter))[0]));
    for (let from = 0; from < total; from += 500) {
      const ids = Array.from({ length: Math.min(500, total - from) }, (_, i) => from + i);
      const out = await multicall(chainId, ids.map((id) => ({ to: col.address, data: SEL.ownerOf + aUint(id) })));
      out.forEach((r, i) => { if (r.ok && same(toAddr(words(r.data)[0]), account)) found.push({ chainId, nft: col.address, id: BigInt(ids[i]) }); });
      onProgress(Math.min(1, (from + 500) / total));
    }
  }
  return found;
}

export async function tokenURI(chainId, nft, id) {
  return decodeString(await call(chainId, nft, SEL.tokenURI + aUint(id)));
}

export async function royalty(chainId, nft, id, price) {
  try {
    const w = words(await call(chainId, nft, SEL.royaltyInfo + aUint(id) + aUint(price)));
    if (w.length < 2 || !toBig(w[0]) || toBig(w[1]) > price) return { receiver: null, amount: 0n };
    return { receiver: toAddr(w[0]), amount: toBig(w[1]) };
  } catch (e) {
    if (e.revert || /revert/i.test(e.message)) return { receiver: null, amount: 0n };
    throw e;
  }
}

export async function listingOf(chainId, nft, id) {
  const w = words(await call(chainId, CHAINS[chainId].market, '0x88700d1c' + aAddr(nft) + aUint(id)));
  return { seller: toAddr(w[0]), price: toBig(w[1]) };
}

export async function isApproved(chainId, nft, id, owner) {
  const market = CHAINS[chainId].market;
  const [one, all] = await Promise.all([
    call(chainId, nft, SEL.getApproved + aUint(id)),
    call(chainId, nft, SEL.isApprovedForAll + aAddr(owner) + aAddr(market)),
  ]);
  return same(toAddr(words(one)[0]), market) || toBig(words(all)[0]) === 1n;
}

export async function proceeds(chainId, account) {
  const market = CHAINS[chainId].market;
  if (!market) return 0n;
  return toBig(words(await call(chainId, market, SEL.proceeds + aAddr(account)))[0]);
}

export const tx = {
  approve: (chainId, nft, id) => ({ chainId, to: nft, data: SEL.approve + aAddr(CHAINS[chainId].market) + aUint(id) }),
  list: (chainId, nft, id, price) => ({ chainId, to: CHAINS[chainId].market, data: SEL.list + aAddr(nft) + aUint(id) + aUint(price) }),
  cancel: (chainId, nft, id) => ({ chainId, to: CHAINS[chainId].market, data: SEL.cancel + aAddr(nft) + aUint(id) }),
  buy: (chainId, nft, id, price) => ({ chainId, to: CHAINS[chainId].market, data: SEL.buy + aAddr(nft) + aUint(id), value: price }),
  withdraw: (chainId) => ({ chainId, to: CHAINS[chainId].market, data: SEL.withdraw }),
};

/* ---------- wallet ---------- */
const found = new Map();
window.addEventListener('eip6963:announceProvider', (e) => found.set(e.detail.info.uuid, e.detail));
window.dispatchEvent(new Event('eip6963:requestProvider'));

export function wallets() {
  if (found.size) return [...found.values()].map((d) => ({ name: d.info.name, provider: d.provider }));
  return window.ethereum ? [{ name: 'Browser wallet', provider: window.ethereum }] : [];
}

export async function ensureChain(provider, chainId) {
  const hex = '0x' + chainId.toString(16);
  const current = async () => Number(await provider.request({ method: 'eth_chainId' }));
  if ((await current()) === chainId) return;
  try {
    await provider.request({ method: 'wallet_switchEthereumChain', params: [{ chainId: hex }] });
  } catch (e) {
    if (e.code !== 4902 && e.data?.originalError?.code !== 4902) throw e;
    const c = CHAINS[chainId];
    await provider.request({ method: 'wallet_addEthereumChain', params: [{ chainId: hex, chainName: c.name, rpcUrls: c.rpc,
      blockExplorerUrls: [c.explorer], nativeCurrency: { name: 'Ether', symbol: 'ETH', decimals: 18 } }] });
  }
  if ((await current()) !== chainId) throw new Error(`Switch your wallet to ${CHAINS[chainId].name} first.`);
}

/** Switch network, dry-run the call, send it from the wallet, then wait for the receipt. */
export async function send(provider, from, { chainId, to, data, value = 0n }, onHash = () => {}) {
  await ensureChain(provider, chainId);
  const request = { from, to, data, value: '0x' + value.toString(16) };
  await rpc(chainId, 'eth_call', [request, 'latest']);
  const hash = await provider.request({ method: 'eth_sendTransaction', params: [request] });
  onHash(hash);
  for (let i = 0; i < 150; i += 1) {
    await new Promise((r) => setTimeout(r, 2000));
    const receipt = await rpc(chainId, 'eth_getTransactionReceipt', [hash]).catch(() => null);
    if (receipt) {
      if (Number(receipt.status) !== 1) throw new Error('The transaction reverted on chain.');
      return hash;
    }
  }
  throw new Error('Still pending after 5 minutes. Check the explorer before retrying.');
}
