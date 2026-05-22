#!/usr/bin/env python3
"""SM2 Key Pair Generator for Agent Gateway

Usage:
    python generate_keys.py <agent_id> [output_dir]

Example:
    python generate_keys.py project_xxx_claude ./keys
"""
import os
import sys
import json
from pathlib import Path


def compute_sm2_public_key(private_key_hex: str) -> str:
    """Derive SM2 public key from private key: P = d * G"""
    from gmssl import sm2

    ecc_table = sm2.default_ecc_table
    p = int(ecc_table["p"], 16)
    a = int(ecc_table["a"], 16)
    b = int(ecc_table["b"], 16)
    gx = int(ecc_table["g"][:64], 16)
    gy = int(ecc_table["g"][64:], 16)
    n = int(ecc_table["n"], 16)

    d = int(private_key_hex, 16)

    def inv_mod(a, m):
        if a < 0:
            a = (a % m + m) % m
        g, x, _ = extended_gcd(a, m)
        if g != 1:
            raise ValueError("Modular inverse does not exist")
        return x % m

    def extended_gcd(a, b):
        if a == 0:
            return b, 0, 1
        gcd, x1, y1 = extended_gcd(b % a, a)
        x = y1 - (b // a) * x1
        y = x1
        return gcd, x, y

    def point_add(p1, p2):
        if p1 is None:
            return p2
        if p2 is None:
            return p1
        x1, y1 = p1
        x2, y2 = p2
        if x1 == x2:
            if y1 == y2:
                l = ((3 * x1 * x1 + a) * inv_mod(2 * y1, p)) % p
            else:
                return None
        else:
            l = ((y2 - y1) * inv_mod(x2 - x1, p)) % p
        x3 = (l * l - x1 - x2) % p
        y3 = (l * (x1 - x3) - y1) % p
        return x3, y3

    def point_mul(k, point):
        result = None
        addend = point
        while k:
            if k & 1:
                result = point_add(result, addend)
            addend = point_add(addend, addend)
            k >>= 1
        return result

    g = (gx, gy)
    px, py = point_mul(d, g)
    pub_key = format(px, '064x') + format(py, '064x')
    return pub_key


def generate_keypair(agent_id: str, output_dir: str = ".") -> dict:
    """Generate SM2 key pair and save to files."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    private_key = os.urandom(32).hex()
    public_key = compute_sm2_public_key(private_key)

    private_file = output_path / f"{agent_id}.private.pem"
    private_file.write_text(private_key)
    os.chmod(private_file, 0o600)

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
