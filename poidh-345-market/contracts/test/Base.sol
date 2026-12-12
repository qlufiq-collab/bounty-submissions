// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

// The few Foundry cheatcodes these tests use, declared here so the tests need no library.
interface Vm {
    function prank(address) external;
    function startPrank(address) external;
    function stopPrank() external;
    function deal(address, uint256) external;
    function expectRevert() external;
    function expectRevert(bytes4) external;
    function createSelectFork(string calldata) external returns (uint256);
}

abstract contract Base {
    Vm internal constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
}

contract MockNFT {
    mapping(uint256 => address) private _owner;
    mapping(uint256 => address) public getApproved;
    mapping(address => mapping(address => bool)) public isApprovedForAll;
    address public royaltyReceiver;
    uint256 public royaltyBps;

    constructor(address receiver, uint256 bps) {
        royaltyReceiver = receiver;
        royaltyBps = bps;
    }

    function setRoyalty(address receiver, uint256 bps) external {
        royaltyReceiver = receiver;
        royaltyBps = bps;
    }

    function mint(address to, uint256 id) external {
        _owner[id] = to;
    }

    function forceMove(uint256 id, address to) external {
        _owner[id] = to;
    }

    function ownerOf(uint256 id) public view returns (address o) {
        o = _owner[id];
        require(o != address(0), "no token");
    }

    function approve(address to, uint256 id) external {
        require(msg.sender == ownerOf(id), "not owner");
        getApproved[id] = to;
    }

    function setApprovalForAll(address op, bool ok) external {
        isApprovedForAll[msg.sender][op] = ok;
    }

    function transferFrom(address from, address to, uint256 id) public {
        require(ownerOf(id) == from, "from");
        require(msg.sender == from || getApproved[id] == msg.sender || isApprovedForAll[from][msg.sender], "approval");
        delete getApproved[id];
        _owner[id] = to;
    }

    function safeTransferFrom(address from, address to, uint256 id) external {
        transferFrom(from, to, id);
        if (to.code.length != 0) {
            require(
                IReceiver(to).onERC721Received(msg.sender, from, id, "") == IReceiver.onERC721Received.selector,
                "receiver"
            );
        }
    }

    function royaltyInfo(uint256, uint256 price) external view returns (address, uint256) {
        return (royaltyReceiver, price * royaltyBps / 10_000);
    }
}

interface IReceiver {
    function onERC721Received(address, address, uint256, bytes calldata) external returns (bytes4);
}
