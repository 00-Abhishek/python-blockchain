# Slate Ledger

A small blockchain that runs on one laptop. Queue a transfer, mine a block, inspect its hash and change a copy to see the validator reject it. Python 3.10+ is the only dependency.

```powershell
python main.py
python main.py serve
```

Open [the explorer](http://127.0.0.1:8052). Alice starts with 100 fictional units and Bob with 25. Queue 10 from Alice to Bob. Mine as Mira and verify the new balances of 90, 35 and 5.

## Two local nodes

1. Keep the first server running. Start a second terminal in this folder and run `python main.py serve --port 8053`.
2. Mine more blocks on [node two](http://127.0.0.1:8053) than on node one.
3. In a third terminal run `python main.py sync --source 8053 --port 8052`. Reopen the first explorer with a fresh GET to see which chain won.

Every non-genesis block requires a SHA-256 hash starting with three hexadecimal zeros. The header covers the parent hash, height, time, miner, ordered transfers and nonce. With equal difficulty the longer valid chain wins. Ties keep the local chain. On a fork, valid unconfirmed transfers can return to the queue.

## JSON API

| Method | Route | Request body |
|---|---|---|
| GET | /chain | Returns blocks and length |
| GET | /state | Returns balances and queue |
| GET | /validate | Replays the chain |
| POST | /transactions/new | `{"sender":"Alice","recipient":"Bob","amount":10}` |
| POST | /mine | `{"miner":"Mira"}` |
| POST | /nodes/resolve | JSON from the peer's GET /chain |

```powershell
Invoke-RestMethod http://127.0.0.1:8052/mine -Method Post -ContentType application/json -Body '{"miner":"Mira"}'
python -m unittest -v
```

## Limits

This is an educational simulator. Anyone with local access can use any account name. There are no signatures, wallets, real funds, durable storage or peer discovery. A restart resets state. POST requests are capped at 64 KiB, so keep the two-node exercise small. Reloading after a form submission may repeat the action.

Inspired by Daniel van Flymen’s [Learn Blockchains by Building One](https://hackernoon.com/learn-blockchains-by-building-one-117428612f46). This implementation uses the Python standard library, a fixed genesis allocation and validation of account balances.
