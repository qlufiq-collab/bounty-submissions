#!/usr/bin/env python3
"""Print the CREATE2 deployment (factory, calldata, resulting address) for each chain.

Run `forge build` first. Anyone can rerun this and compare the calldata with the
deployment transaction. Needs `cast` from Foundry on PATH.
"""
import json
import subprocess
import sys
from pathlib import Path

FACTORY = "0x4e59b44847b379578588920cA78FbF26C0B4956C"  # deterministic deployment proxy
V1 = "0xdfFE8A4a4103f968Ffd61fd082D08c41dCf9b940"
V2 = "0xDdfb1A53E7b73Dba09f79FCA24765C593D447a80"
V3 = "0x27E117Cc9A8DA363442e7Bd0618939E3EEEACF6A"
V3_ETH = "0x9c5F45D5e1382e4058D334d93C6c01442012a4D9"
COLLECTIONS = {1: [V3_ETH], 8453: [V2, V3], 42161: [V1, V2, V3]}


def cast(*args: str) -> str:
    return subprocess.run(["cast", *args], check=True, capture_output=True, text=True).stdout.strip()


def build() -> dict:
    root = Path(__file__).resolve().parent
    code = json.loads((root / "out/PoidhMarket.sol/PoidhMarket.json").read_text())["bytecode"]["object"]
    salt = cast("keccak", "poidh-claim-market-1")
    result = {}
    for chain, collections in COLLECTIONS.items():
        args = cast("abi-encode", "constructor(address[])", f"[{','.join(collections)}]")
        init = code + args[2:]
        address = cast("create2", "--deployer", FACTORY, "--salt", salt, "--init-code", init).split()[0]
        result[str(chain)] = {"factory": FACTORY, "address": address, "data": salt + init[2:], "constructorArgs": args}
    return result


if __name__ == "__main__":
    json.dump(build(), sys.stdout, indent=1)
