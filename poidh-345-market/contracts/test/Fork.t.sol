// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {PoidhMarket} from "../src/PoidhMarket.sol";
import {Base} from "./Base.sol";

interface INft {
    function ownerOf(uint256) external view returns (address);
    function approve(address, uint256) external;
    function royaltyInfo(uint256, uint256) external view returns (address, uint256);
}

interface ISafe {
    function getOwners() external view returns (address[] memory);
}

/// @notice Full list → cancel → list → buy → withdraw cycle against the six live poidh collections.
/// Run with: ETH_RPC=... ARB_RPC=... BASE_RPC=... forge test --match-contract ForkTest
contract ForkTest is Base {
    address constant ARB_V1 = 0xdfFE8A4a4103f968Ffd61fd082D08c41dCf9b940;
    address constant ARB_V2 = 0xDdfb1A53E7b73Dba09f79FCA24765C593D447a80;
    address constant ARB_V3 = 0x27E117Cc9A8DA363442e7Bd0618939E3EEEACF6A;
    address constant BASE_V2 = 0xDdfb1A53E7b73Dba09f79FCA24765C593D447a80;
    address constant BASE_V3 = 0x27E117Cc9A8DA363442e7Bd0618939E3EEEACF6A;
    address constant ETH_V3 = 0x9c5F45D5e1382e4058D334d93C6c01442012a4D9;

    address constant BUYER = address(0xB0B0B0B0);

    receive() external payable {}

    function testFork_arbitrum() public {
        vm.createSelectFork("arbitrum");
        address[] memory cols = new address[](3);
        (cols[0], cols[1], cols[2]) = (ARB_V1, ARB_V2, ARB_V3);
        PoidhMarket m = new PoidhMarket(cols);
        _cycle(m, ARB_V1, true);
        _cycle(m, ARB_V2, true);
        _cycle(m, ARB_V3, false);
    }

    function testFork_base() public {
        vm.createSelectFork("base");
        address[] memory cols = new address[](2);
        (cols[0], cols[1]) = (BASE_V2, BASE_V3);
        PoidhMarket m = new PoidhMarket(cols);
        _cycle(m, BASE_V2, true);
        _cycle(m, BASE_V3, false);
    }

    function testFork_mainnet() public {
        vm.createSelectFork("mainnet");
        address[] memory cols = new address[](1);
        cols[0] = ETH_V3;
        PoidhMarket m = new PoidhMarket(cols);
        _cycle(m, ETH_V3, false);
    }

    /// @dev a live token held by a plain account, searched from id 1 upwards
    function _find(address nft) internal view returns (uint256, address) {
        for (uint256 id = 1; id < 3000; ++id) {
            try INft(nft).ownerOf(id) returns (address holder) {
                if (holder.code.length == 0) return (id, holder);
            } catch {}
        }
        revert("no token");
    }

    function _cycle(PoidhMarket m, address nft, bool hasRoyalty) internal {
        uint256 start = address(m).balance; // a forked address can already hold some wei
        (uint256 id, address holder) = _find(nft);
        address receiver;
        uint256 royalty;
        if (hasRoyalty) {
            (receiver, royalty) = INft(nft).royaltyInfo(id, 1 ether);
            require(royalty == 0.05 ether && receiver != address(0), "collection royalty changed");
            require(ISafe(receiver).getOwners().length > 0, "royalty receiver can call withdraw");
        }

        vm.startPrank(holder);
        INft(nft).approve(address(m), id);
        m.list(nft, id, 0.5 ether);
        require(INft(nft).ownerOf(id) == address(m), "escrow");
        m.cancel(nft, id);
        require(INft(nft).ownerOf(id) == holder, "cancel");
        INft(nft).approve(address(m), id);
        m.list(nft, id, 1 ether);
        vm.stopPrank();

        vm.deal(BUYER, 1 ether);
        vm.prank(BUYER);
        m.buy{value: 1 ether}(nft, id);
        require(INft(nft).ownerOf(id) == BUYER, "buyer owns");
        require(m.proceeds(holder) == 1 ether - royalty, "seller credit");
        require(m.proceeds(receiver) == royalty, "royalty credit");

        uint256 before = holder.balance;
        vm.prank(holder);
        m.withdraw();
        require(holder.balance == before + 1 ether - royalty, "seller paid");
        if (royalty != 0) {
            before = receiver.balance;
            vm.prank(receiver);
            m.withdraw();
            require(receiver.balance == before + royalty, "royalty paid");
        }
        require(address(m).balance == start && m.listingCount() == 0, "nothing left behind");
    }
}
