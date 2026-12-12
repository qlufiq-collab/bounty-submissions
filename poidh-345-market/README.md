# Claim Market: a marketplace for poidh NFTs

Built for [poidh arbitrum bounty 345](https://poidh.xyz/arbitrum/bounty/345). Fixed-price listings for all six poidh claim NFT collections on Ethereum, Arbitrum and Base.

**Live app:** https://qlufiq-collab.github.io/bounty-submissions/poidh-345-market/

## Contracts

One immutable `PoidhMarket` per chain, same source, collection list fixed in the constructor.

| Chain | Address | Collections |
|---|---|---|
| Arbitrum | `0xFe556c4FF96Df1BE932972C20062314461b4D814` | v1 `0xdffe…b940`, v2 `0xddfb…7a80`, v3 `0x27e1…cf6a` |
| Base | `0x7e7227F42aBF6398764D3C489F88b0a045649DCf` | v2 `0xddfb…7a80`, v3 `0x27e1…cf6a` |
| Ethereum | `0x4cb4B70608fc2d195136cEDDa6f666D3Fa518D9b` | v3 `0x9c5f…a4d9` |

- No owner, no admin function, no proxy, no pause, no market fee. No `receive` or `fallback`.
- Escrow: `list` moves the token into the contract; only the seller can `cancel`.
- `buy` requires `msg.value` to equal the listed price exactly.
- Pull payments only: a sale credits `proceeds[seller]` and the ERC-2981 royalty receiver; each calls `withdraw()` (or `withdrawTo(address)` if it cannot receive ETH).
- Royalties: v1 and v2 report 5% through ERC-2981 to a Safe, which can call `withdraw()`. v3 has no ERC-2981, so no royalty.
- Any frontend can read every listing with `listingCount()` and `getListings(offset, limit)`. No indexer needed.

## Tests

```
cd contracts
forge test --no-match-contract ForkTest                  # 13 unit/fuzz + 2 invariants
ETH_RPC=… ARB_RPC=… BASE_RPC=… forge test --match-contract ForkTest
```

- `test/PoidhMarket.t.sol`: listing, buying, cancelling, paging, reentrancy, a seller that cannot receive ETH, fuzzed royalty split.
- `test/Invariant.t.sol`: 32,768 random calls; the balance always equals what is owed, and the listing table always matches the escrowed tokens.
- `test/Fork.t.sol`: list, cancel, relist, buy and withdraw against all six live collections, including the royalty payout to the Safe.
- The tests declare the few cheatcodes they need in `test/Base.sol`; there are no library dependencies.
- Slither reports only the two intended low-level calls.

The web app was run end to end in a real browser against forks of the three chains (scan, approve, list, buy, cancel, withdraw).

## Deployment

`contracts/deploy.py` prints the CREATE2 calldata for each chain (deterministic deployment proxy `0x4e59…956C`, salt `keccak256("poidh-claim-market-1")`, solc 0.8.28, optimizer 200 runs, cancun).

Deployment record. Source is verified on each chain's block explorer and on Sourcify (`exact_match`):

| Chain | Verified contract | Deployment transaction |
|---|---|---|
| Arbitrum | https://arbiscan.io/address/0xFe556c4FF96Df1BE932972C20062314461b4D814#code | https://arbiscan.io/tx/0x813231d152c60ac1ad8184601ba0fcbb0cfbe32b383f995ac34415cc5e8e59b2 |
| Base | https://basescan.org/address/0x7e7227F42aBF6398764D3C489F88b0a045649DCf#code | https://basescan.org/tx/0x038c628046b97687c810fce4b90bb62e4be531b8c2cf7572a7cd71e9404f5966 |
| Ethereum | https://etherscan.io/address/0x4cb4B70608fc2d195136cEDDa6f666D3Fa518D9b#code | https://etherscan.io/tx/0xeb14c55355a5aabba6b4e4e22fc6ea03f3d8951a1ff5486f2be0b5e92c432ca0 |

![The app on local forks with one test listing per collection](claim.png)

## Web app

Plain HTML, CSS and JavaScript (`index.html`, `app.js`, `chain.js`, `config.js`): no framework, no third-party script, no third-party API besides public RPC endpoints and the NFT metadata hosts.

- v1 and v2 tokens are found through `ERC721Enumerable`. v3 has no enumeration, so the app asks `ownerOf` for every claim id through Multicall3.
- Wallets are discovered with EIP-6963; on a phone without an injected wallet the app links into MetaMask or Coinbase Wallet.
- To run locally: `python3 -m http.server` in this folder.

## Limits

- Not audited by a third party.
- A token sent to the market with a plain `transferFrom` (not through `list`) cannot be recovered; nobody has that power. `safeTransferFrom` to the market is rejected.

MIT, see `LICENSE`.
