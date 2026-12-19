# Write examples to test the client-matching checks

Our system decides which records from different sources belong to the same client, and adds up each client's money. We want your judgement of what it **should** do, written down before you see what it does.

Use made-up companies and numbers only. No real client data.

## What to do

Open `records.csv` in a spreadsheet and set every column to **Text** first, so tax numbers are not changed. Write two to ten small examples, one row per record, then save as CSV.

| Column | What to write |
| --- | --- |
| `example` | A number. Rows with the same number are tried together, and nothing else. |
| `what_it_tries` | In a few words, the situation you are testing |
| `source` | `reference` (the client list), `lending`, `deposits` or `trade` |
| `name` | The name as that source would write it |
| `tax_id` | Exactly as that source would send it. Leave empty if it sends nothing. |
| `currency` | GBP, USD or EUR. Lending and deposits only. |
| `amount` | For example 1500 or 1500.50. Lending and deposits only. |
| `loan_type` | `commercial` or `personal`. Lending only. |
| `belongs_to` | **Your judgement.** See below. |

In `belongs_to`, write one of:

- a letter, `A`, `B` and so on, for the client the record belongs to. Each client needs one `reference` row with its letter and tax number.
- `missing tax id`, if the record has no usable tax number and should wait for someone to sort it out;
- `unknown client`, if it has a tax number that belongs to no client in your example.

## The shape of an example

| example | what_it_tries | source | name | tax_id | currency | amount | loan_type | belongs_to |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | a simple loan | reference | Alpha Ltd | 111111111 | | | | A |
| 1 | a simple loan | lending | Alpha Ltd | 111111111 | GBP | 1000 | commercial | A |

## Situations worth trying

Think about what goes wrong in your own work: a record with no tax number; one company written two ways; two companies with similar names; a tax number typed differently in two sources; one client with several products or currencies.

Send the saved `records.csv` back when you are done.
