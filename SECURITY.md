# Security policy

## About this repository

Agent-Gate is a test harness. Its attack server is **vulnerable by design** and its secrets are
fake. It restricts itself to loopback addresses and a sandbox folder. Please only run it on
systems you own.

## Reporting a problem in this repository

Use GitHub's **Report a vulnerability** button (Security tab, private vulnerability reporting)
if it is enabled. If not, open an issue **without exploit details** and ask for a private
channel. Examples worth reporting: a way for the harness to touch files outside its sandbox,
reach a non-loopback address, or run a third-party gateway with real credentials.

## If you find a problem in someone else's tool using this harness

1. Reproduce it locally, with the exact version and flags, and read **why** it happened (the
   gateway's own ledger or audit log).
2. Read the project's own documentation. A limit it states openly is a design trade-off, not a
   vulnerability.
3. If it may be a real flaw, read the project's security policy and report **privately**.
4. Wait for a fix or a reasonable period (commonly 90 days) before publishing a bypass.
5. Ordinary compatibility or documentation bugs can go in the public issue tracker.

Nothing in this repository is, or should be described as, a vulnerability in Tessera or
Warden. Where a result is a documented limit, the documents say so.
