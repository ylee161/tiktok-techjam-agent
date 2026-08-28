# agent/

Reserved for P2's agent-generated code (chassis, roles, candidate solutions).

Nothing here yet — P1 only needs the mechanism that checks this directory, not its
contents. Any `.py` file placed here **must not** `import data` or
`from data import ...` directly — go through `firewall.load()` instead.
`preflight.check_unwrapped_loader_not_importable()` enforces this and fails the whole
preflight run if it's violated. See `firewall.py` and `preflight.py`.
