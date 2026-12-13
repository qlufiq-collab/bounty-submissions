#!/usr/bin/env python3
"""Turn a copy of the poidh app into a static, read-only theme demo.

Run inside the demo copy (never the PR branch). It removes server routes,
replays recorded API responses, disables wallets and exports static files.
"""
import json
import shutil
from pathlib import Path

ROOT = Path.cwd()
BASE = '/bounty-submissions/poidh-1596-christmas-theme/demo'
assert ROOT.name == 'demo', 'run inside the demo copy only'


def read(p):
    return (ROOT / p).read_text()


def write(p, s):
    (ROOT / p).write_text(s)


def sub(p, old, new):
    s = read(p)
    assert s.count(old) == 1, (p, old)
    write(p, s.replace(old, new))


# Server-only routes cannot be exported.
for d in ['api', 'account', 'd', 'a', 'tx', '.well-known', 'bounties', 'ideas']:
    shutil.rmtree(ROOT / 'src/app' / d, ignore_errors=True)
(ROOT / 'src/middleware.ts').unlink(missing_ok=True)

write('src/app/(home)/page.tsx', """import { Suspense } from 'react';
import HomePage from './HomePage';

export default function Home() {
  return (
    <Suspense>
      <HomePage />
    </Suspense>
  );
}
""")
write('src/app/(home)/layout.tsx', """import HomeHeading from '@/components/feed/HomeHeading';
import LatestClaimImages from '@/components/feed/LatestClaimImages';
import RecentPayouts from '@/components/feed/RecentPayouts';
import WelcomeToPoidh from '@/components/feed/WelcomeToPoidh';

export default function HomeLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <HomeHeading />
      <WelcomeToPoidh />
      <LatestClaimImages />
      <RecentPayouts />
      {children}
    </>
  );
}
""")
for page in ['explore', 'leaderboard', 'feed']:
    write(f'src/app/{page}/layout.tsx', """export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
""")

# Bounty pages: one static page for every bounty shown on the demo home page.
shutil.rmtree(ROOT / 'src/app/[netname]/bounty/[id]/data')
write('src/trpc/demo-bounties.json', (ROOT.parent / 'demo-bounties.json').read_text())
write('src/app/[netname]/bounty/[id]/page.tsx', '''import { Suspense } from 'react';
import BountyPage from './BountyPage';
import bounties from '@/trpc/demo-bounties.json';

export const dynamicParams = false;

export function generateStaticParams() {
  return (bounties as string[][]).map(([netname, id]) => ({ netname, id }));
}

export default function Bounty({
  params,
}: {
  params: { netname: string; id: string };
}) {
  return (
    <Suspense>
      <BountyPage params={params} searchParams={{}} />
    </Suspense>
  );
}
''')
write('src/app/[netname]/bounty/[id]/layout.tsx', '''export default function Layout({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}
''')

# Links that lead outside the exported pages stay put instead of hitting a 404.
write('src/trpc/demo-guard.ts', '''import bounties from './demo-bounties.json';

const BASE = '__BASE__';
const PAGES = [
  '',
  'feed',
  'explore',
  'leaderboard',
  'analytics',
  'terms',
  'privacy',
  ...(bounties as string[][]).map(([netname, id]) => `${netname}/bounty/${id}`),
];

/** Inline script: runs before the app, so it also covers route prefetching. */
export const demoGuard = `(function(){
  var base = ${JSON.stringify(BASE)};
  var pages = ${JSON.stringify(PAGES)};
  function missing(href) {
    var url = new URL(href, location.href);
    if (url.origin !== location.origin) return false;
    var path = url.pathname.indexOf(base) === 0 ? url.pathname.slice(base.length) : url.pathname;
    path = path.replace(/index[.]txt$/, '').replace(/^[/]+|[/]+$/g, '');
    return pages.indexOf(path) === -1;
  }
  var realFetch = window.fetch;
  function guarded(input) {
    var href = String((input && input.url) || input);
    if (/[?&]_rsc=/.test(href) && missing(href)) return new Promise(function () {});
    return realFetch.apply(window, arguments);
  }
  // A getter keeps the guard in place even if a library reassigns fetch.
  Object.defineProperty(window, 'fetch', {
    configurable: true,
    get: function () { return guarded; },
    set: function (next) { if (next !== guarded) realFetch = next; }
  });
  function note(text) {
    var el = document.createElement('div');
    el.textContent = text;
    el.setAttribute('role', 'status');
    el.style.cssText = 'position:fixed;left:50%;bottom:96px;transform:translateX(-50%);z-index:2000;padding:8px 14px;border-radius:999px;background:rgba(0,0,0,.85);color:#fff;font:12px monospace;white-space:nowrap';
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 2200);
  }
  window.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[href]');
    if (!link) return;
    var href = link.getAttribute('href');
    if (href.charAt(0) === '#' || !missing(link.href)) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    note('this page is not part of the theme demo');
  }, true);
})();`;
'''.replace('__BASE__', BASE))
# Without a boundary, pages reading the query string lose the server-rendered <head>.
sub('src/app/layout.tsx', '        <ThemeProvider>\n', '        <Suspense>\n        <ThemeProvider>\n')
sub('src/app/layout.tsx', '        </ThemeProvider>\n', '        </ThemeProvider>\n        </Suspense>\n')
sub('src/app/layout.tsx', "import ChristmasSnow", "import { Suspense } from 'react';\nimport ChristmasSnow")
sub('src/app/layout.tsx', "import ChristmasSnow", "import { demoGuard } from '@/trpc/demo-guard';\nimport ChristmasSnow")
sub('src/app/layout.tsx', "      <head>\n", "      <head>\n        <script dangerouslySetInnerHTML={{ __html: demoGuard }} />\n")

sub('src/app/layout.tsx', '      <head>\n', f"      <head>\n        <link rel='icon' href='{BASE}/favicon.ico' />\n")
# The demo opens in the theme under review; the pull request keeps the old default.
sub('src/app/layout.tsx', "t = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';", "t = 'christmas';")
sub('src/context/ThemeContext.tsx', ''': window.matchMedia('(prefers-color-scheme: dark)').matches
          ? 'dark'
          : 'light';''', ": 'christmas';")

# The header ticker reads a saved snapshot instead of the API route.
(ROOT / 'public/demo-analytics.json').write_bytes((ROOT.parent / 'demo-analytics.json').read_bytes())
sub('src/components/AnalyticsDashboard.tsx',
    "const path = filter ? '/api/analytics/wallet' : detail ? '/api/analytics/transactions' : '/api/analytics';",
    f"const path = '{BASE}/demo-analytics.json';")
sub('src/components/AnalyticsDashboard.tsx', '`/analytics?${params.toString()}`', f'`{BASE}/analytics/?${{params.toString()}}`')
# Public drafts live in the app database: the snapshot has none.
sub('src/components/feed/FeedTimeline.tsx', 'await fetch(`/api/bounty-drafts/recent?offset=${pageParam}`);',
    'new Response(JSON.stringify({ drafts: [], nextOffset: null }));')
sub('src/components/global/AnalyticsTicker.tsx', "fetch('/api/analytics')", f"fetch('{BASE}/demo-analytics.json')")

# Root layout: no request-bound data, no analytics, a visible demo notice.
sub('src/app/layout.tsx', "import { cookies, headers } from 'next/headers';\n", '')
sub('src/app/layout.tsx', """  const headersList = headers();
  const referer = headersList.get('referer');
  const url = referer ? String(referer) : '';
  const walletCookie = cookies().get(WALLET_COOKIE_NAME)?.value;
""", """  const walletCookie = undefined;
""")
sub('src/app/layout.tsx', "import { WALLET_COOKIE_NAME } from '@/utils/walletCookieName';\n", '')
sub('src/app/layout.tsx', "        <link rel='canonical' href={url} />\n", '')
sub('src/app/layout.tsx', "import { Analytics } from '@vercel/analytics/next';\n", '')
sub('src/app/layout.tsx', "        <Analytics />\n", """        <div
          style={{
            position: 'fixed',
            top: 0,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 60,
            padding: '1px 10px',
            borderRadius: '0 0 8px 8px',
            background: 'rgba(0,0,0,0.72)',
            color: '#fff',
            fontSize: 10,
            whiteSpace: 'nowrap',
            pointerEvents: 'none',
          }}
        >
          demo · sample data · wallet off · unofficial
        </div>
""")
sub('src/app/layout.tsx', "export const revalidate = 300;\n", '')

# No wallets at all, so the demo can never ask anyone to sign anything.
s = read('src/wagmiConfig.ts')
start = s.index('export const createWagmiConfig = () =>')
end = s.index('export const config = createWagmiConfig();')
s = s[:start] + """export const createWagmiConfig = () =>
  createConfig({
    chains: [mainnet, arbitrum, base],
    connectors: [],
    transports: {
      [arbitrum.id]: http(),
      [base.id]: http(),
      [mainnet.id]: http(),
    },
    ssr: true,
    storage: walletStorage,
  });

""" + s[end:]
s = s.replace("import { http } from 'viem';\n", "import { http } from 'viem';\nimport { createConfig } from 'wagmi';\n")
write('src/wagmiConfig.ts', s)

# Replay recorded responses instead of calling a server.
fixtures = json.loads((ROOT.parent / 'trpc-fixtures.json').read_text())
def last_page(node):
    # The snapshot holds one page per list: drop cursors so scrolling stops there.
    if isinstance(node, dict):
        return {k: None if k == 'nextCursor' else last_page(v) for k, v in node.items()}
    if isinstance(node, list):
        return [last_page(v) for v in node]
    return node


write('src/trpc/demo-fixtures.json', json.dumps(last_page(fixtures)))
write('src/trpc/demo-fetch.ts', """import fixtures from './demo-fixtures.json';

type Recorded = Record<string, Record<string, unknown>>;
const store = fixtures as unknown as Recorded;
const EMPTY = { result: { data: { json: null } } };

/** Stand-in for the API: answers tRPC GETs from a recorded snapshot. */
export async function demoFetch(input: RequestInfo | URL): Promise<Response> {
  const url = new URL(String(input), 'http://demo.invalid');
  const names = url.pathname.split('/api/trpc/')[1].split(',');
  const inputs = JSON.parse(url.searchParams.get('input') || '{}');
  const body = names.map((name, i) => {
    const byInput = store[name] || {};
    const exact = byInput[JSON.stringify(inputs[i] ?? null)];
    // Lookups keyed by an address must not borrow someone else's answer.
    const loose = name.startsWith('neynar.') || name.startsWith('web3.fetchHuman');
    return exact ?? (loose ? EMPTY : Object.values(byInput)[0]) ?? EMPTY;
  });
  return new Response(JSON.stringify(body), {
    headers: { 'content-type': 'application/json' },
  });
}
""")
s = read('src/trpc/client.tsx')
assert s.count('transformer: superjson,') == 2
s = s.replace('transformer: superjson,', 'transformer: superjson,\n      fetch: demoFetch,')
s = s.replace("import { makeQueryClient } from './query-client';\n",
              "import { makeQueryClient } from './query-client';\nimport { demoFetch } from './demo-fetch';\n")
write('src/trpc/client.tsx', s)

# GitHub Pages serves the demo from a sub-folder.
for p in list((ROOT / 'src').rglob('*.tsx')) + list((ROOT / 'src').rglob('*.css')) + [ROOT / 'src/wagmiConfig.ts']:
    t = p.read_text()
    n = t
    for prefix in ['images', 'fonts']:
        for q in ["'", '"']:
            n = n.replace(f"{q}/{prefix}/", f"{q}{BASE}/{prefix}/")
    if n != t:
        p.write_text(n)

s = read('next.config.js')
if '  async rewrites() {' in s:
    s = s[:s.index('  async rewrites() {')] + s[s.index('  async redirects() {'):]
a = s.index('  async redirects() {')
e = s.index('\n};\n\nmodule.exports')
s = s[:a] + f"""  output: 'export',
  trailingSlash: true,
  basePath: '{BASE}',
  typescript: {{ ignoreBuildErrors: true }},""" + s[e:]
write('next.config.js', s)
print('demo patched')
