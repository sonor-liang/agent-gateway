#!/usr/bin/env python3
"""SM2 Key Pair Generator for Agent Gateway

Usage:
    python generate_keys.py <agent_id> [output_dir]

Example:
    python generate_keys.py project_xxx_claude ./keys
"""
import os
import sys
from pathlib import Path

from gmssl import sm2


def generate_keypair(agent_id: str, output_dir: str = ".") -> dict:
    """Generate SM2 key pair and save to files."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Generate random 32-byte private key
    private_key = os.urandom(32).hex()

    # Derive public key from private key
    sm2_crypt = sm2.CryptSM2(private_key=private_key, public_key=None)
    public_key = sm2_crypt.public_key_to_bytes().hex()

    # Save private key (chmod 600 for security)
    private_file = output_path / f"{agent_id}.private.pem"
    private_file.write_text(private_key)
    os.chmod(private_file, 0o600)

    # Save public key
    public_file = output_path / f"{agent_id}.public.pem"
    public_file.write_text(public_key)

    return {
        "agent_id": agent_id,
        "public_key": public_key,
        "private_file": str(private_file),
        "public_file": str(public_file),
    }


def main():
    if len(sys.argv) < 2:
        print("Usage: python generate_keys.py <agent_id> [output_dir]")
        print("Example: python generate_keys.py project_xxx_claude ./keys")
        sys.exit(1)

    agent_id = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "."

    print(f"Generating SM2 key pair for: {agent_id}")
    result = generate_keypair(agent_id, output_dir)

    print()
    print(result["agent_id"])
    print()
    print("--- Your Public Key (submit this to admin) ---")
    print(result["public_key"])
    print("----------------------------------------------")
    print()
    print(f"Private key saved to: {result['private_file']}")
    print(f"Public key saved to:  {result['public_file']}")
    print()
    print("KEEP YOUR PRIVATE KEY SAFE! NEVER SHARE IT.")


if __name__ == "__main__":
    main()
