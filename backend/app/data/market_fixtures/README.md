# Market-data fixtures (synthetic)

These files are **not real prices**. They are a seeded random walk produced by
`backend/scripts/make_market_fixtures.py`, written in the response shape that
CoinGecko documents for `/simple/price` and `/coins/{id}/market_chart`.

They exist because CoinGecko could not be reached from the environment this
project was built in. With `MARKET_DATA_MODE=fixtures` the app serves them
instead of calling the API, which keeps tests offline and repeatable.
