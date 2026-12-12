// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {PoidhMarket} from "../src/PoidhMarket.sol";
import {Base, MockNFT} from "./Base.sol";

/// @dev Random list / cancel / buy / reprice / withdraw by three accounts over nine tokens.
contract Handler is Base {
    PoidhMarket public market;
    MockNFT public nft;
    address[3] public actors = [address(0xA1), address(0xA2), address(0xA3)];
    address public constant ARTIST = address(0xA57);
    uint256 public constant TOKENS = 9;
    uint256 public sales;

    constructor() {
        nft = new MockNFT(ARTIST, 500);
        address[] memory cols = new address[](1);
        cols[0] = address(nft);
        market = new PoidhMarket(cols);
        for (uint256 id = 1; id <= TOKENS; ++id) {
            nft.mint(actors[id % 3], id);
        }
        for (uint256 i; i < 3; ++i) {
            vm.prank(actors[i]);
            nft.setApprovalForAll(address(market), true);
        }
    }

    function list(uint256 idSeed, uint96 price) external {
        uint256 id = idSeed % TOKENS + 1;
        address holder = nft.ownerOf(id);
        if (holder == address(market) || price == 0) return;
        vm.prank(holder);
        market.list(address(nft), id, price);
    }

    function cancel(uint256 idSeed) external {
        uint256 id = idSeed % TOKENS + 1;
        (address seller,) = market.getListing(address(nft), id);
        if (seller == address(0)) return;
        vm.prank(seller);
        market.cancel(address(nft), id);
    }

    function buy(uint256 idSeed, uint256 who) external {
        uint256 id = idSeed % TOKENS + 1;
        (address seller, uint256 price) = market.getListing(address(nft), id);
        if (seller == address(0)) return;
        address buyer = actors[who % 3];
        vm.deal(buyer, buyer.balance + price);
        vm.prank(buyer);
        market.buy{value: price}(address(nft), id);
        ++sales;
    }

    function withdraw(uint256 who) external {
        address account = who % 4 == 3 ? ARTIST : actors[who % 3];
        if (market.proceeds(account) == 0) return;
        vm.prank(account);
        market.withdraw();
    }
}

contract InvariantTest is Base {
    Handler handler;

    function setUp() public {
        handler = new Handler();
    }

    function targetContracts() public view returns (address[] memory targets) {
        targets = new address[](1);
        targets[0] = address(handler);
    }

    function invariant_marketHoldsExactlyWhatItOwes() public view {
        PoidhMarket m = handler.market();
        uint256 owed = m.proceeds(handler.ARTIST());
        for (uint256 i; i < 3; ++i) {
            owed += m.proceeds(handler.actors(i));
        }
        require(address(m).balance == owed, "balance != owed");
    }

    function invariant_listingsMatchEscrow() public view {
        PoidhMarket m = handler.market();
        MockNFT nft = handler.nft();
        uint256 escrowed;
        for (uint256 id = 1; id <= handler.TOKENS(); ++id) {
            (address seller, uint256 price) = m.getListing(address(nft), id);
            bool held = nft.ownerOf(id) == address(m);
            require(held == (seller != address(0)) && held == (price != 0), "escrow != listing");
            if (held) ++escrowed;
        }
        PoidhMarket.Item[] memory page = m.getListings(0, 100);
        require(page.length == escrowed && m.listingCount() == escrowed, "count");
        uint256 seen;
        for (uint256 i; i < page.length; ++i) {
            (address seller, uint256 price) = m.getListing(address(nft), page[i].tokenId);
            require(page[i].seller == seller && page[i].price == price && seen & (1 << page[i].tokenId) == 0, "page");
            seen |= 1 << page[i].tokenId;
        }
    }
}
