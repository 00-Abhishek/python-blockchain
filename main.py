"""Local blockchain playground with a JSON API and an interactive explorer."""
import argparse
from copy import deepcopy
from html import escape
from http.client import HTTPConnection
import json

from ledger import Ledger, REWARD, validate
from web import serve


def api(node, method, path, data):
    if method == "GET":
        if path == "/chain":
            return 200, {"chain": node.chain, "length": len(node.chain)}
        if path == "/state":
            return 200, {"balances": node.state()[0], "pending": node.pending}
        if path == "/validate":
            validate(node.chain)
            return 200, {"valid": True}
    elif method == "POST":
        if path == "/transactions/new":
            return 201, node.submit(data["sender"], data["recipient"], data["amount"])
        if path == "/mine":
            return 201, node.mine(data["miner"])
        if path == "/nodes/resolve":
            return 200, {"replaced": node.adopt(data["chain"]), "height": len(node.chain)-1}
    return 404, {"error": "Unknown method or route."}


def transfers(rows):
    return "".join(f'<p>{t["sender"]} → {t["recipient"]} · <b>{t["amount"]}</b> units</p>'
                   for t in rows)


def render(node, data):
    action = data.get("action")
    message = ""
    if action == "submit":
        node.submit(data["sender"], data["recipient"], int(data["amount"]))
        message = "Transfer queued. Mine a block to confirm it."
    elif action == "mine":
        block = node.mine(data["miner"])
        message = f'Block {block["height"]} confirmed after {block["nonce"] + 1:,} attempts.'
    elif action == "verify":
        validate(node.chain)
        message = "Every block, link and balance passed validation."
    elif action == "tamper":
        clone = deepcopy(node.chain)
        clone[-1]["nonce"] += 1
        try:
            validate(clone)
        except ValueError as exc:
            message = f"Changed one nonce on a copy. Validator rejected it. {exc}"
    wallets = "".join(f"<div><label>{n}</label><div class='big'>{v}</div></div>"
                      for n, v in sorted(node.state()[0].items()))
    history = ""
    for b in reversed(node.chain):
        miner = f'{b["miner"]} earned {REWARD} units' if b["height"] else "Initial allocation"
        history += f"""<article><span class="score">#{b['height']}</span><h3>{miner}</h3>
        <code>{b['hash']}</code><p>Nonce {b['nonce']} · Parent {b['previous'][:14]}…</p>
        {transfers(b['transactions'])}</article>"""
    return f"""<div class="kicker">Height {len(node.chain)-1} · Fixed difficulty</div>
    <h1>Block explorer</h1><p>Local simulation with fictional units. Restarting resets the chain.</p>
    <section><small>Confirmed balances</small><div class="row" style="gap:38px">{wallets}</div>
    <b>{escape(message)}</b></section>
    <div class="grid"><section><h2>Send units</h2><form method="post">
    <div class="row"><label>From<input required name="sender" value="Alice"></label>
    <label>To<input required name="recipient" value="Bob"></label></div>
    <p><label>Units<input required type="number" name="amount" min="1" value="10"></label></p>
    <button name="action" value="submit">Queue transfer</button></form></section>
    <section><h2>Pending · {len(node.pending)}</h2>{transfers(node.pending) or '<p>No transfers waiting.</p>'}
    <form method="post"><p><label>Miner<input name="miner" required value="Mira"></label></p>
    <button name="action" value="mine">Mine block</button></form></section></div>
    <section><form method="post" class="row">
    <button name="action" value="verify">Verify chain</button>
    <button class="alt" name="action" value="tamper">Tamper with a copy</button></form></section>
    <small>Blocks · newest first</small><section>{history}</section>"""


def sync(source, target):
    """Relay a chain between two independently running loopback nodes."""
    src = HTTPConnection("127.0.0.1", source, timeout=5)
    dst = HTTPConnection("127.0.0.1", target, timeout=5)
    try:
        src.request("GET", "/chain")
        reply = src.getresponse()
        if reply.status != 200:
            raise ValueError(f"Source returned HTTP {reply.status}.")
        payload = reply.read()
        dst.request("POST", "/nodes/resolve", payload, {"Content-Type": "application/json"})
        reply = dst.getresponse()
        if reply.status != 200:
            raise ValueError(f"Target returned HTTP {reply.status}.")
        return json.loads(reply.read())
    finally:
        src.close()
        dst.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=["demo", "serve", "sync"], default="demo")
    parser.add_argument("--port", type=int, default=8052, help="server or destination port")
    parser.add_argument("--source", type=int, default=8053)
    args = parser.parse_args()
    node = Ledger()
    if args.action == "serve":
        serve("Slate Ledger", "#3447ae", lambda p: render(node, p), args.port,
              lambda m, path, d: api(node, m, path, d))
    elif args.action == "sync":
        try:
            print(sync(args.source, args.port))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    else:
        node.submit("Alice", "Bob", 10)
        block = node.mine("Mira")
        print("First block:", block["hash"])
        print("Confirmed:", dict(node.state()[0]))
        peer = Ledger()
        print("Peer adopted longer valid chain:", peer.adopt(node.chain))
        block["transactions"][0]["amount"] = 99
        try:
            validate([node.chain[0], block])
        except ValueError as exc:
            print("Edited copy rejected:", exc)


if __name__ == "__main__":
    main()
