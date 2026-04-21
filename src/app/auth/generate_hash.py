from __future__ import annotations

import argparse

from app.auth import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate PBKDF2 password hash for config.yaml")
    parser.add_argument("password", help="Plain text password")
    parser.add_argument("--iterations", type=int, default=390000)
    args = parser.parse_args()

    print(hash_password(args.password, iterations=args.iterations))


if __name__ == "__main__":
    main()
