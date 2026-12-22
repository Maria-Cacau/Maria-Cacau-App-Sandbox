"""Fails when an installed package differs from the lock."""
import re, sys, tomllib
from importlib.metadata import distributions
norm = lambda name: re.sub(r"[-_.]+", "-", name).lower()
locked = {norm(p["name"]): p.get("version") for p in tomllib.load(open(sys.argv[1], "rb"))["package"]}
seen = {norm(d.metadata["Name"]): d.version for d in distributions()}
wrong = {n: (v, locked[n]) for n, v in seen.items() if locked.get(n) and v != locked[n]}
outside = sorted(set(seen) - set(locked))
print("compared", len(set(seen) & set(locked)), "| wrong", wrong, "| outside the lock", outside)
sys.exit(bool(wrong) or len(set(seen) & set(locked)) < 10)
