// SimpleStorage.sol
pragma solidity ^0.8.0;

contract SimpleStorage {
    uint256 public storedData;

    /// @notice Sets the stored data to the provided value
    function set(uint256 x) public {
        storedData = x;
    }
} 