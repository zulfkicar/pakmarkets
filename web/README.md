# Ask PakMarkets

[Open the assistant](https://zulfkicar.github.io/pakmarkets/ask/) · [Explore V1](https://zulfkicar.github.io/pakmarkets/) · [Read the data guide](../METHODS.md)

Ask PakMarkets answers questions from the local V1 index and the Parquet files in a browser. No application server, account or API key is required.

## Questions to try

| Ask | What to check |
|---|---|
| Compare IMAGE and IMAGER2 on 16 April 2024 | Two rows with distinct closing prices, PKR 11.75 and PKR 0.96 |
| And on 25 March 2024? | The same instruments and a different date |
| What is the difference between return_1 and gross_return? | Definitions, timing and eligibility |
| Why are some PSX opening prices missing? | Trading observations, missing prices and range requirements |
| Total HBL volume in 2025 | 594,781,249 units across 250 recorded dates |
| What was 3-month KIBOR on 15 January 2025? | Bid 11.66, offer 11.91 and midpoint 11.785 |
| What are the price limits on 10 June 2024 for PKR 139.71? | The 8.5% period and the rounded moves |
| Which price limits applied on 22 July 2024? | Period 17, with a 10% move in either direction and a PKR 1 minimum |
| Show 5 rows from psx_price_limit_schedule | Regime dates, both rates, minimum moves, the tick, coverage and evidence |
| List columns in index_members | Field names, types and coverage |
| Show 5 rows from sbp_bill_tenors with cutoff_yield | A sample, query and link to the table |

Use the directory to find fields by name or definition. Choose **Show examples** to inspect values. Review **View SQL and filters** before using a result. **Save CSV** exports the displayed rows. Select **New chat** to clear the conversation and its follow-up context.

## How retrieval and calculation work

1. The search index contains the table and field dictionaries, guide sections, price-limit schedule from the Calendar tables, issuer names, security codes, annual activity and coverage. [index_data.py](index_data.py) reads the published files and validates their hashes.
2. [search.mjs](search.mjs) ranks passages using BM25, vocabulary normalization, exact field names and table context. [answers.mjs](answers.mjs) uses the retrieved passages, structured metadata and fixed source links to assemble an answer.
3. [parse.mjs](parse.mjs) interprets supported dates, instruments, table IDs and follow-ups. [planner.mjs](planner.mjs) builds bounded read-only queries from known names, validated dates and fixed calculations. The model cannot write or execute SQL. [query.mjs](query.mjs) runs DuckDB-Wasm in a worker, using static file ranges or locally selected files. The displayed SQL uses the package paths.
4. Enabling **Local AI** downloads the 271 MB [SmolLM2-360M-Instruct Q4_K_M](https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/tree/7be6f65f1db715fe5dc5a4634c0d459b4eed42ec) model from this site. [language.mjs](language.mjs) runs the model with Wllama in the browser. For supported questions it summarizes retrieved text in a short sentence. The interface suppresses some weakly grounded text. It cannot detect every error. Check the cited definition, source row or calculation.

The assistant supports common lookups, counts, basic comparisons and rankings. It can misunderstand unusual questions. A displayed sample may cover only the first few matches. Some instruments share issuers, and different providers can report the same index. Confirm identity, units and the time window before comparing rows. The chat is intended for historical data navigation and calculation. It has no live market feed.

## Local files and privacy

Opening the extracted ZIP’s `index.html` works without a network connection. Choose **Ask PakMarkets**, then **Use local files** and select the Parquet files or the extracted folder. Directory selection depends on browser support. The application checks selected files in 8 MiB blocks against the packaged hashes. Local files remain in the tab. Closing or reloading clears the file handles and conversation.

The web edition fetches the application, data ranges and optional model weights from GitHub Pages. File paths and ordinary connection information can appear in hosting logs. No question text, answer, selected file contents or API credentials are sent to a model service. The downloaded editions use the same search and calculation code. The optional model download is only offered on the site. See the [runtime and model notices](../docs/ask/notices.txt).

## Build and test

Use Node.js 22 or later and Python 3.11 or later with DuckDB. Run the following from the repository root. The data argument is an extracted full ZIP.

```sh
npm ci --prefix web --ignore-scripts
python web/get_parquet.py
npm run build --prefix web
python web/index_data.py path/to/PakMarkets-V1 docs/ask/data.js
node --test web/test/answers.test.mjs
```

Copy `web/build/app.js`, `web/build/query.js`, `web/build/language.js`, `web/index.html` and `web/ask.css` to `docs/ask/` after a build. Keep the notices with them. The Parquet extension is pinned and its native signature check remains enabled.

For a complete static preview, assemble a fresh directory. The site builder verifies all data files and the model against their pinned sizes and SHA-256 digests.

```sh
python web/make_site.py public --local path/to/PakMarkets-V1
python -m http.server 8000 --bind 127.0.0.1 --directory public
```

Open the local server root. Omitting `--local` fetches the public release data. The optional `--weights` argument accepts a directory containing `ask/smollm2-q4.gguf`. Without it, the builder retrieves the pinned file from Hugging Face. The manual Pages workflow builds the same static directory.
