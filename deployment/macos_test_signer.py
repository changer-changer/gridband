"""Load only GridBand's dedicated encrypted testnet owner from macOS Keychain.

Importing this module does not load credentials. Do not use this adapter with
another wallet or chain. The caller must verify testnet genesis before loading.
"""
import ctypes as c
import sys
from pathlib import Path

from bittensor.wallet import Wallet

OWNER = "5HR4z48DPaUyqDdEgXDQMpv4nscSYewiYfDzYSgBRHRiH15r"
NAME = "gridband-testnet-2026"
SERVICE = b"GridBand Bittensor Testnet"
WALLET_DIR = Path.home() / ".local/share/gridband-testnet/wallets"


def load_wallet():
    security = c.CDLL("/System/Library/Frameworks/Security.framework/Security")
    find = security.SecKeychainFindGenericPassword
    find.argtypes = (c.c_void_p, c.c_uint32, c.c_char_p, c.c_uint32, c.c_char_p,
                     c.POINTER(c.c_uint32), c.POINTER(c.c_void_p), c.c_void_p)
    find.restype = c.c_int32
    free = security.SecKeychainItemFreeContent
    free.argtypes = (c.c_void_p, c.c_void_p)
    free.restype = c.c_int32
    account = NAME.encode()
    length = c.c_uint32()
    pointer = c.c_void_p()
    status = find(None, len(SERVICE), SERVICE, len(account), account,
                  c.byref(length), c.byref(pointer), None)
    if status != 0:
        raise RuntimeError(f"dedicated test wallet Keychain lookup failed ({status})")
    try:
        unlock_password = c.string_at(pointer, length.value).decode("utf-8")
    finally:
        free(None, pointer)

    class DedicatedWallet(Wallet):
        def get_coldkey(self, password=None):
            return super().get_coldkey(password or unlock_password)

    wallet = DedicatedWallet(name=NAME, path=str(WALLET_DIR))
    if wallet.coldkeypub.ss58_address != OWNER or not wallet.coldkey_file.is_encrypted():
        raise RuntimeError("unexpected account or unencrypted coldkey")
    return wallet


def main(argv):
    from execute_testnet import main as run

    if not argv or argv[0] not in ("register", "activate"):
        raise SystemExit("usage: macos_test_signer.py {register|activate} [options]")
    if any(arg == "--owner" or arg.startswith("--owner=") or
           arg == "--hotkey" or arg.startswith("--hotkey=") for arg in argv):
        raise SystemExit("this adapter accepts only its dedicated owner and hotkey")
    identity = ["--owner", OWNER]
    if argv[0] == "register":
        wallet = Wallet(name=NAME, path=str(WALLET_DIR))
        identity += ["--hotkey", wallet.hotkeypub.ss58_address]
    return run([*argv, *identity], wallet_loader=lambda: load_wallet().get_coldkey())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
