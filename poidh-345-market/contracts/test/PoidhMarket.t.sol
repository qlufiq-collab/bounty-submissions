// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {PoidhMarket} from "../src/PoidhMarket.sol";
import {Base, MockNFT} from "./Base.sol";

contract Attacker {
    PoidhMarket private market;
    bool public reentryBlocked;

    constructor(PoidhMarket m) {
        market = m;
    }

    function sell(MockNFT nft, uint256 id, uint256 price) external {
        nft.approve(address(market), id);
        market.list(address(nft), id, price);
    }

    function pull() external {
        market.withdraw();
    }

    receive() external payable {
        try market.withdraw() {}
        catch {
            reentryBlocked = true;
        }
    }
}

contract Refuses {
    function sell(PoidhMarket market, MockNFT nft, uint256 id) external {
        nft.approve(address(market), id);
        market.list(address(nft), id, 1 ether);
    }

    function pull(PoidhMarket market) external {
        market.withdraw();
    }

    function pullTo(PoidhMarket market, address payable to) external {
        market.withdrawTo(to);
    }
}

contract PoidhMarketTest is Base {
    MockNFT nft;
    MockNFT other;
    PoidhMarket market;
    address seller = address(0xA11CE);
    address buyer = address(0xB0B);
    address artist = address(0xA57);

    function setUp() public {
        nft = new MockNFT(artist, 500);
        other = new MockNFT(address(0), 0);
        address[] memory cols = new address[](1);
        cols[0] = address(nft);
        market = new PoidhMarket(cols);
        for (uint256 id = 1; id <= 5; ++id) {
            nft.mint(seller, id);
        }
        vm.prank(seller);
        nft.setApprovalForAll(address(market), true);
        vm.deal(buyer, 100 ether);
    }

    function _list(uint256 id, uint256 price) internal {
        vm.prank(seller);
        market.list(address(nft), id, price);
    }

    function test_listEscrowsTheToken() public {
        _list(1, 1 ether);
        require(nft.ownerOf(1) == address(market), "not escrowed");
        (address s, uint256 p) = market.getListing(address(nft), 1);
        require(s == seller && p == 1 ether && market.listingCount() == 1, "listing");
    }

    function test_buyCreditsSellerAndRoyaltyThenEachPulls() public {
        _list(1, 2 ether);
        vm.prank(buyer);
        market.buy{value: 2 ether}(address(nft), 1);
        require(nft.ownerOf(1) == buyer, "buyer");
        require(market.proceeds(artist) == 0.1 ether && market.proceeds(seller) == 1.9 ether, "split");
        require(seller.balance == 0 && artist.balance == 0, "nothing is pushed");
        vm.prank(seller);
        market.withdraw();
        vm.prank(artist);
        market.withdraw();
        require(seller.balance == 1.9 ether && artist.balance == 0.1 ether && address(market).balance == 0, "paid");
        vm.expectRevert(PoidhMarket.NothingToWithdraw.selector);
        vm.prank(seller);
        market.withdraw();
    }

    function test_wrongPriceReverts() public {
        _list(1, 1 ether);
        vm.expectRevert(PoidhMarket.WrongPrice.selector);
        vm.prank(buyer);
        market.buy{value: 0.9 ether}(address(nft), 1);
        vm.expectRevert(PoidhMarket.WrongPrice.selector);
        vm.prank(buyer);
        market.buy{value: 1.1 ether}(address(nft), 1);
    }

    function test_cancelReturnsTokenOnlyToSeller() public {
        _list(1, 1 ether);
        vm.expectRevert(PoidhMarket.NotSeller.selector);
        vm.prank(buyer);
        market.cancel(address(nft), 1);
        vm.prank(seller);
        market.cancel(address(nft), 1);
        require(nft.ownerOf(1) == seller && market.listingCount() == 0, "cancel");
        vm.expectRevert(PoidhMarket.NotListed.selector);
        vm.prank(buyer);
        market.buy{value: 1 ether}(address(nft), 1);
    }

    function test_approvedOperatorCannotListSomeoneElsesToken() public {
        vm.prank(seller);
        nft.setApprovalForAll(buyer, true);
        vm.expectRevert(PoidhMarket.NotTokenOwner.selector);
        vm.prank(buyer);
        market.list(address(nft), 1, 1 wei);
    }

    function test_unsupportedCollectionAndZeroPrice() public {
        other.mint(seller, 1);
        vm.expectRevert(PoidhMarket.Unsupported.selector);
        vm.prank(seller);
        market.list(address(other), 1, 1 ether);
        vm.expectRevert(PoidhMarket.ZeroPrice.selector);
        vm.prank(seller);
        market.list(address(nft), 1, 0);
    }

    function test_directSafeTransferCannotStrandAToken() public {
        vm.expectRevert();
        vm.prank(seller);
        nft.safeTransferFrom(seller, address(market), 1);
        require(nft.ownerOf(1) == seller, "stranded");
    }

    function test_reentrantWithdrawGetsNothingExtra() public {
        Attacker a = new Attacker(market);
        nft.mint(address(a), 9);
        a.sell(nft, 9, 1 ether);
        _list(1, 5 ether);
        vm.startPrank(buyer);
        market.buy{value: 1 ether}(address(nft), 9);
        market.buy{value: 5 ether}(address(nft), 1);
        vm.stopPrank();
        a.pull();
        require(a.reentryBlocked(), "reentry ran");
        require(address(a).balance == 0.95 ether, "attacker got more");
        require(address(market).balance == 5.05 ether, "others money moved");
    }

    function test_sellerThatCannotReceiveUsesWithdrawTo() public {
        Refuses r = new Refuses();
        nft.mint(address(r), 9);
        r.sell(market, nft, 9);
        vm.prank(buyer);
        market.buy{value: 1 ether}(address(nft), 9);
        vm.expectRevert(PoidhMarket.PayoutFailed.selector);
        r.pull(market);
        require(market.proceeds(address(r)) == 0.95 ether, "kept");
        r.pullTo(market, payable(address(0xCAFE)));
        require(address(0xCAFE).balance == 0.95 ether, "sent");
    }

    function test_pagingSurvivesRemovalsInTheMiddle() public {
        for (uint256 id = 1; id <= 5; ++id) {
            _list(id, id * 1 ether);
        }
        vm.prank(seller);
        market.cancel(address(nft), 2);
        vm.prank(buyer);
        market.buy{value: 1 ether}(address(nft), 1);
        PoidhMarket.Item[] memory all = market.getListings(0, 100);
        require(all.length == 3, "count");
        uint256 seen;
        for (uint256 i; i < all.length; ++i) {
            require(all[i].seller == seller && all[i].price == all[i].tokenId * 1 ether, "row");
            seen |= 1 << all[i].tokenId;
        }
        require(seen == (1 << 3 | 1 << 4 | 1 << 5), "ids");
        require(market.getListings(2, 100).length == 1 && market.getListings(3, 1).length == 0, "paging");
        // the moved entry can still be cancelled
        for (uint256 id = 3; id <= 5; ++id) {
            vm.prank(seller);
            market.cancel(address(nft), id);
        }
        require(market.listingCount() == 0, "empty");
    }

    function test_tokenPulledOutOfEscrowCanBeListedAgainWithoutDuplicates() public {
        _list(1, 1 ether);
        nft.forceMove(1, buyer); // a collection that moves tokens by itself
        vm.expectRevert();
        vm.prank(address(0xD00D));
        market.buy{value: 0}(address(nft), 1);
        vm.startPrank(buyer);
        nft.approve(address(market), 1);
        market.list(address(nft), 1, 3 ether);
        vm.stopPrank();
        (address s, uint256 p) = market.getListing(address(nft), 1);
        require(s == buyer && p == 3 ether && market.listingCount() == 1, "relist");
    }

    function testFuzz_splitAlwaysAddsUp(uint96 price, uint16 bps) public {
        if (price == 0) return;
        nft.setRoyalty(artist, bps); // above 10000 means the royalty exceeds the price: ignored
        _list(1, price);
        vm.deal(buyer, price);
        vm.prank(buyer);
        market.buy{value: price}(address(nft), 1);
        require(market.proceeds(seller) + market.proceeds(artist) == price, "lost wei");
        require(address(market).balance == price, "balance");
    }

    function test_constructorRejectsEmptyAndNonContract() public {
        vm.expectRevert(PoidhMarket.NoCollections.selector);
        new PoidhMarket(new address[](0));
        address[] memory cols = new address[](1);
        cols[0] = address(0xDEAD);
        vm.expectRevert(PoidhMarket.NotAContract.selector);
        new PoidhMarket(cols);
    }
}
