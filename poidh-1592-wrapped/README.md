# poidh Wrapped 2026 (poidh bounty #1592)

Paste a wallet address or ENS name and get that wallet's 2026 on poidh: story slides, the full list with links, and a card
sized for X (1200×675) or Farcaster (1080×1080). Also: compare two wallets, and a wrap of all of poidh in 2026.

Live: https://qlufiq-collab.github.io/bounty-submissions/poidh-1592-wrapped/
Bounty: https://poidh.xyz/base/bounty/1592

Read-only: no sign-up, no wallet connection, nothing to sign, no keys, no transactions. Static files, no server, no build
step, no third-party scripts.

## Where the data comes from
| What | Source |
|---|---|
| A wallet's bounties and claims | `https://poidh.xyz/account/<address>/data` (read in your browser) |
| Pot of a winning claim | `all2026.json`, or `https://poidh.xyz/<chain>/bounty/<id>/data` for newer wins |
| ENS name to address | `https://api.ensideas.com/ens/resolve/<name>` |
| Proof pictures | the `proofUri` of the claim (image, or JSON with an `image` field) |
| All of poidh | `all2026.json`, built by `snapshot.py` from the public bounty JSON |

## How it is counted (`stats.js`)
- **2026** means `createdAt` from 1 January to 31 December 2026, UTC.
- **Chains:** Base, Arbitrum and Ethereum mainnet, ETH bounties only (Degen is left out, as the bounty asks).
- **Bounties posted / funded:** `relationship.createdByProfile` / `fundedByProfile`, dated by the bounty's creation.
- **ETH put in:** the wallet's `contributionAmount` on funded 2026 bounties that were not canceled, split into paid out
  (completed) and still in escrow (open).
- **Claims sent / won:** claims dated 2026; won means `claimStatus = won`. The win rate uses decided claims only
  (won + not selected).
- **ETH in pots won:** the sum of the pot (`amount`) of the bounties behind the won claims, the same way poidh's own
  "earned" total adds up. It is the pot, before protocol fees.
- **Winning streak:** consecutive wins in claim order; pending and canceled claims neither add nor break.
- **Favourite kind and persona:** simple keyword and threshold rules, only for fun.

Limits: the account data has no date for when a wallet joined someone else's pot or when a claim was accepted, so both are
dated by the bounty or claim creation. There is no page for a single claim on poidh.xyz, so claim links open the bounty.

## Run it
    python3 -m http.server            # then open http://localhost:8000
    node test.js                      # counting rules
    python3 snapshot.py all2026.json .cache   # rebuild the all-of-poidh numbers (slow on purpose: poidh rate limits)

MIT (see LICENSE). Proof pictures belong to the people who posted them. Built with AI help.
