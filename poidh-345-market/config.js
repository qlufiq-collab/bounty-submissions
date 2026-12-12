// Addresses and public endpoints. Everything else is read from the chain.
export const MULTICALL = '0xcA11bde05977b3631167028862bE2a173976CA11';
export const SOURCE_URL = 'https://github.com/qlufiq-collab/bounty-submissions/tree/main/poidh-345-market';

const V1 = '0xdfFE8A4a4103f968Ffd61fd082D08c41dCf9b940';
const V2 = '0xDdfb1A53E7b73Dba09f79FCA24765C593D447a80';
const V3 = '0x27E117Cc9A8DA363442e7Bd0618939E3EEEACF6A';
const V3_ETH = '0x9c5F45D5e1382e4058D334d93C6c01442012a4D9';

export const CHAINS = {
  42161: {
    name: 'Arbitrum',
    rpc: ['https://arbitrum-one-rpc.publicnode.com', 'https://arb1.arbitrum.io/rpc'],
    explorer: 'https://arbiscan.io',
    market: '0xFe556c4FF96Df1BE932972C20062314461b4D814',
    poidh: '0x5555Fa783936C260f77385b4E153B9725feF1719',
    collections: [
      { address: V1, version: 'v1', enumerable: true },
      { address: V2, version: 'v2', enumerable: true },
      { address: V3, version: 'v3', enumerable: false },
    ],
  },
  8453: {
    name: 'Base',
    rpc: ['https://base-rpc.publicnode.com', 'https://mainnet.base.org'],
    explorer: 'https://basescan.org',
    market: '0x7e7227F42aBF6398764D3C489F88b0a045649DCf',
    poidh: '0x5555Fa783936C260f77385b4E153B9725feF1719',
    collections: [
      { address: V2, version: 'v2', enumerable: true },
      { address: V3, version: 'v3', enumerable: false },
    ],
  },
  1: {
    name: 'Ethereum',
    rpc: ['https://ethereum-rpc.publicnode.com', 'https://eth.drpc.org'],
    explorer: 'https://etherscan.io',
    market: '0x4cb4B70608fc2d195136cEDDa6f666D3Fa518D9b',
    poidh: '0xE731dFadBFf20542E10D09D26Fc71445C70d4232',
    collections: [{ address: V3_ETH, version: 'v3', enumerable: false }],
  },
};
