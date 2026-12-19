# poidh base/1607: measured feedback on Explore and Feed

Entry for https://poidh.xyz/base/bounty/1607 (New Explore & Feed Pages: Share Your Feedback).
Date of testing: 2026-12-19. Logged out (no wallet connected). This entry is AI-assisted: an AI agent ran the browser sessions and the measurements for the account holder, and the numbers below come from those real requests.

How I used the pages: Explore at 1440x900 and 1024x768 in a real Chromium, and at 375x812 (touch emulation, 2x DPR); Feed at the same sizes. I used search, every status tab, the sort and reward filters, the three shortcut pills (highest rewards, no claims yet, hidden gems), "load more", and on Feed the activity tabs (claims, wins, funding, votes) and the chain filter. I read the network log, the console, the DOM and the accessibility tree.

## 1. Most important: avatars are shipped as `original` and shrunk with CSS

Both pages request profile pictures from imagedelivery.net as the `original` (or `rectcrop3`) variant and draw them at 20 px (Explore cards) and 32-36 px (Feed). Numbers below were fetched with a browser `Accept` header (`image/avif,image/webp,...`), so format negotiation is already applied (without that header the same URL returns a 920 KB PNG, so these are the conservative numbers).

| page | distinct avatars | bytes as served | same IDs at `/w=72` | ratio | largest single avatar |
|---|---|---|---|---|---|
| Explore, first page (15 cards) | 8 | 434 KB | 13.2 KB | 33x | 154 KB (shown at 20 px) |
| Feed, after scrolling the first page | 17 | 1,871 KB | 31.6 KB | 59x | 498 KB, a 2000x1500 original shown at 36 px |

`/w=72` (2x for retina) answered 200 with an AVIF of 0.9-3 KB for all 25 IDs, so flexible variants are enabled on the account. The fix is to render avatars through a small variant and keep `original` for the profile page. Per-image data: `avatar-bytes.json`.

Timing in my run (one run, my connection): the first bounty card was in the DOM about 0.5 s after navigation (DOMContentLoaded 713 ms, load 823 ms, LCP 1.0 s), but the avatar requests took about 6.6 s each to complete (Resource Timing `duration`), so the cards can sit with empty circles for several seconds on a slower link.

Reproduce:

```bash
ACC='Accept: image/avif,image/webp,image/apng,image/*,*/*;q=0.8'
B=https://imagedelivery.net/BXluQx4ige9GuW0Ia56BHw
curl -s -H "$ACC" -o /dev/null -w '%{size_download} %{content_type}\n' $B/7d0b4b27-d062-40a5-620f-28ee8b8d3300/original   # 510454 image/webp
curl -s -H "$ACC" -o /dev/null -w '%{size_download} %{content_type}\n' $B/7d0b4b27-d062-40a5-620f-28ee8b8d3300/w=72        # 2245 image/avif
```

## 2. A 404 in the console on every desktop load

`GET https://poidh.xyz/skill.md?_rsc=...` returns 404 on both /explore and /feed at desktop width. The footer link "agents" points at `/skill.md`, which is a static markdown file: a direct GET returns `200 text/markdown`, but the Next.js `<Link>` prefetch asks for it as an RSC payload and gets 404. A plain `<a href>` (or `prefetch={false}`) removes the error. It did not show up in my 375 px runs.

## 3. Feed filters are not in the URL

Clicking wins, funding, votes or the chain filter leaves the address at `/feed` (no query, no hash). A filtered feed can't be linked, and back/reload can't restore it. Explore already does this well (`?tab=bounties&claims=zero&sort=highest&minReward=5`), so the two pages are inconsistent.

## 4. Explore shortcut pills are order-dependent and show no pressed state

Observed URL after each click:

- no claims yet -> `claims=zero`
- then hidden gems -> `claims=zero&sort=oldest&minReward=5`
- then highest rewards -> `claims=zero&sort=highest&minReward=5` (highest-paid unclaimed: useful)
- starting from highest rewards (`sort=highest`) and then clicking hidden gems silently replaces it with `sort=oldest&minReward=5&claims=zero`.

The pills carry identical classes in every state and no `aria-pressed`; the only sign of state is the "more filters (3)" counter. Make them real toggles and show which ones are on.

## 5. Accessibility

- The header menu (hamburger) button has no accessible name: no text, no aria-label, no title, no svg title. The accessibility tree lists it as a bare `button`.
- /explore has no `h1` (the page title "explore bounties on poidh" is an `h2`); /feed's only `h1` is the emoji camera, so a screen reader announces "camera with flash".
- Four images on Feed desktop have an empty `alt`.

## 6. Mobile vs desktop

- First content position: Explore first card top is y=427 of 812 on mobile (53% of the first screen is controls) and y=603 of 900 on desktop (67%). Feed first item: y=353 of 812 mobile, y=395 of 900 desktop.
- No horizontal scroll on either page at 375 px, 0 broken images, no console errors on mobile.
- The Feed trending sidebar (trending bounties / users / latest bounties) is rendered at 1024 px and wider, and not rendered at all at 375 px (0 `h2` in the DOM). On Feed it is the fastest way to discover bounties, so mobile loses the best part.

## Preference and what would bring me back

Feed for discovery (the trending sidebar sits in the first screen and claims show their images), Explore for deciding (search plus filters that live in the URL). I would browse regularly if Feed were shareable (point 3), if Explore offered an ending-soon sort, and if repeated claims on one bounty were grouped (in my first screen, 5 of the first 10 Feed items were claims on the same bounty, Snowmoon Part B).

## Files

- `explore-desktop-1440x900.png`, `feed-desktop-1440x900.png`: first screen at 1440x900 (real Chromium, 2026-12-19).
- `explore-mobile-375x812-2x.png`, `feed-mobile-375x812-2x.png`: first screen at 375x812, 2x DPR.
- `avatar-bytes.json`: per-avatar bytes for the table in section 1.
