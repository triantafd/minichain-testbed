"""Wallet: ECDSA keypair generation, signing, and verification."""

from __future__ import annotations

from dataclasses import dataclass

from ecdsa import SECP256k1, BadSignatureError, SigningKey, VerifyingKey


@dataclass(frozen=True, slots=True)
class Wallet:
    """Holds a private/public keypair for signing transactions."""

    private_key: SigningKey
    public_key: VerifyingKey

    @classmethod
    def create(cls) -> Wallet:
        """Generate a fresh random keypair."""
        sk = SigningKey.generate(curve=SECP256k1)
        return cls(private_key=sk, public_key=sk.get_verifying_key())

    @classmethod
    def from_private_key_hex(cls, hex_string: str) -> Wallet:
        """Restore a wallet from a hex-encoded private key."""
        sk = SigningKey.from_string(bytes.fromhex(hex_string), curve=SECP256k1)
        return cls(private_key=sk, public_key=sk.get_verifying_key())

    def private_key_hex(self) -> str:
        return self.private_key.to_string().hex()

    def public_key_hex(self) -> str:
        return self.public_key.to_string().hex()

    def sign(self, message: bytes) -> bytes:
        """Sign arbitrary bytes and return the raw signature."""
        return self.private_key.sign(message)

    @staticmethod
    def verify(
        public_key_hex: str,
        message: bytes,
        signature: bytes,
    ) -> bool:
        """Verify a signature against a public key (hex) and message."""
        try:
            vk = VerifyingKey.from_string(
                bytes.fromhex(public_key_hex), curve=SECP256k1
            )
            vk.verify(signature, message)
            return True
        except BadSignatureError:
            return False
