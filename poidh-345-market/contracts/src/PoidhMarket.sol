// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/// @title PoidhMarket
/// @notice Fixed-price, escrowed marketplace for poidh claim NFTs. No owner, no fee, no proxy, no pause:
/// after deployment nobody can change the collection list or touch another account's NFT or ETH.
/// Sale money and royalties are only credited; each account withdraws its own balance (pull payments).
contract PoidhMarket {
    struct Listing {
        address seller;
        uint96 slot; // index in _keys plus one
        uint256 price;
    }

    struct Key {
        address nft;
        uint256 tokenId;
    }

    struct Item {
        address nft;
        uint256 tokenId;
        address seller;
        uint256 price;
    }

    bytes4 private constant ROYALTY_INFO = 0x2a55205a; // royaltyInfo(uint256,uint256)

    mapping(address nft => bool) public isSupported;
    mapping(address account => uint256) public proceeds;
    mapping(address nft => mapping(uint256 tokenId => Listing)) private _listings;
    Key[] private _keys;
    address[] private _collections;
    bool private transient _locked;

    event Listed(address indexed nft, uint256 indexed tokenId, address indexed seller, uint256 price);
    event Cancelled(address indexed nft, uint256 indexed tokenId, address indexed seller);
    event Sold(
        address indexed nft,
        uint256 indexed tokenId,
        address indexed seller,
        address buyer,
        uint256 price,
        address royaltyReceiver,
        uint256 royalty
    );
    event Withdrawn(address indexed account, address indexed to, uint256 amount);

    error NoCollections();
    error NotAContract();
    error Unsupported();
    error ZeroPrice();
    error NotTokenOwner();
    error NotListed();
    error NotSeller();
    error WrongPrice();
    error NothingToWithdraw();
    error BadRecipient();
    error PayoutFailed();
    error Reentered();

    modifier nonReentrant() {
        if (_locked) revert Reentered();
        _locked = true;
        _;
        _locked = false;
    }

    constructor(address[] memory collections_) {
        if (collections_.length == 0) revert NoCollections();
        for (uint256 i; i < collections_.length; ++i) {
            if (collections_[i].code.length == 0) revert NotAContract();
            isSupported[collections_[i]] = true;
        }
        _collections = collections_;
    }

    /// @notice Escrow a token you own and offer it at `price` wei. Approve this contract first.
    function list(address nft, uint256 tokenId, uint256 price) external nonReentrant {
        if (!isSupported[nft]) revert Unsupported();
        if (price == 0) revert ZeroPrice();
        // the holder itself must list: an approved operator cannot list someone else's token as its own
        if (IERC721Like(nft).ownerOf(tokenId) != msg.sender) revert NotTokenOwner();
        // only possible if a collection moved the token out of escrow by itself: drop the dead entry
        if (_listings[nft][tokenId].seller != address(0)) _remove(nft, tokenId);
        _keys.push(Key(nft, tokenId));
        _listings[nft][tokenId] = Listing(msg.sender, uint96(_keys.length), price);
        IERC721Like(nft).transferFrom(msg.sender, address(this), tokenId);
        emit Listed(nft, tokenId, msg.sender, price);
    }

    /// @notice Take your listed token back.
    function cancel(address nft, uint256 tokenId) external nonReentrant {
        address seller = _listings[nft][tokenId].seller;
        if (seller == address(0)) revert NotListed();
        if (seller != msg.sender) revert NotSeller();
        _remove(nft, tokenId);
        IERC721Like(nft).transferFrom(address(this), msg.sender, tokenId);
        emit Cancelled(nft, tokenId, msg.sender);
    }

    /// @notice Buy a listed token. `msg.value` must equal the current price exactly, so a price that
    /// changed after you signed (cancel and relist) makes the purchase revert instead of overpaying.
    function buy(address nft, uint256 tokenId) external payable nonReentrant {
        Listing memory item = _listings[nft][tokenId];
        if (item.seller == address(0)) revert NotListed();
        if (msg.value != item.price) revert WrongPrice();
        _remove(nft, tokenId);
        (address receiver, uint256 royalty) = _royalty(nft, tokenId, item.price);
        if (royalty != 0) proceeds[receiver] += royalty;
        proceeds[item.seller] += item.price - royalty;
        IERC721Like(nft).transferFrom(address(this), msg.sender, tokenId);
        emit Sold(nft, tokenId, item.seller, msg.sender, item.price, receiver, royalty);
    }

    /// @notice Send your sale proceeds or royalties to yourself.
    function withdraw() external {
        _withdraw(payable(msg.sender));
    }

    /// @notice Send your own balance to another address, for accounts that cannot receive ETH directly.
    function withdrawTo(address payable to) external {
        if (to == address(0) || to == address(this)) revert BadRecipient();
        _withdraw(to);
    }

    function collections() external view returns (address[] memory) {
        return _collections;
    }

    function getListing(address nft, uint256 tokenId) external view returns (address seller, uint256 price) {
        Listing storage l = _listings[nft][tokenId];
        return (l.seller, l.price);
    }

    function listingCount() external view returns (uint256) {
        return _keys.length;
    }

    /// @notice Page through every active listing. Order is not stable across sales and cancels.
    function getListings(uint256 offset, uint256 limit) external view returns (Item[] memory page) {
        uint256 total = _keys.length;
        if (offset >= total) return page;
        uint256 count = total - offset;
        if (limit < count) count = limit;
        page = new Item[](count);
        for (uint256 i; i < count; ++i) {
            Key storage k = _keys[offset + i];
            Listing storage l = _listings[k.nft][k.tokenId];
            page[i] = Item(k.nft, k.tokenId, l.seller, l.price);
        }
    }

    function _withdraw(address payable to) private nonReentrant {
        uint256 amount = proceeds[msg.sender];
        if (amount == 0) revert NothingToWithdraw();
        proceeds[msg.sender] = 0;
        (bool ok,) = to.call{value: amount}("");
        if (!ok) revert PayoutFailed();
        emit Withdrawn(msg.sender, to, amount);
    }

    function _remove(address nft, uint256 tokenId) private {
        uint256 index = _listings[nft][tokenId].slot - 1;
        uint256 last = _keys.length - 1;
        if (index != last) {
            Key memory moved = _keys[last];
            _keys[index] = moved;
            _listings[moved.nft][moved.tokenId].slot = uint96(index + 1);
        }
        _keys.pop();
        delete _listings[nft][tokenId];
    }

    /// @dev ERC-2981 where the collection has it. A collection without it, a short answer, a zero
    /// receiver or a royalty above the price all mean no royalty, so a sale can never get stuck.
    function _royalty(address nft, uint256 tokenId, uint256 price)
        private
        view
        returns (address receiver, uint256 royalty)
    {
        (bool ok, bytes memory data) = nft.staticcall(abi.encodeWithSelector(ROYALTY_INFO, tokenId, price));
        if (!ok || data.length < 64) return (address(0), 0);
        (uint256 rawReceiver, uint256 amount) = abi.decode(data, (uint256, uint256));
        if (rawReceiver == 0 || rawReceiver > type(uint160).max || amount > price) return (address(0), 0);
        return (address(uint160(rawReceiver)), amount);
    }
}

interface IERC721Like {
    function ownerOf(uint256 tokenId) external view returns (address);
    function transferFrom(address from, address to, uint256 tokenId) external;
}
