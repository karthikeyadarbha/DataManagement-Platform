# Test: BCBS 239 split by clause (Open Knowledge Format)

Run 2026-12-20. **Result: not adopted. Splitting by clause made little difference to search.**

- On all four documents it found 11 of 22, against 10 today. With 22 questions, one is noise.
- On BCBS 239 alone it found 14 (13 with titles), against 14 today.
- Ten rules were missed however the text was cut, so the cut is not what limits the search.
- It did return less text, and no quote was split across two pieces.

The questions are the 22 drafted rules in a model's wording, not questions people asked.
To run again: `python split_clauses.py`, then the command at the top of `retrieval_test.py`.

## All four documents

| BCBS 239 cut | Whole quote in top 6 | in top 3 | first | At least 60% of quote in top 6 | Words returned |
| --- | --- | --- | --- | --- | --- |
| As today: 150-word blocks | 10 of 22 | 8 | 5 | 10 | 798 |
| Control: 150-word blocks, clause reader | 10 of 22 | 8 | 5 | 10 | 797 |
| By clause | 11 of 22 | 9 | 6 | 11 | 709 |
| By clause, with its title | 11 of 22 | 10 | 4 | 11 | 682 |

## BCBS 239 only

| BCBS 239 cut | Whole quote in top 6 | in top 3 | first | At least 60% of quote in top 6 | Words returned |
| --- | --- | --- | --- | --- | --- |
| As today: 150-word blocks | 14 of 22 | 12 | 5 | 15 | 752 |
(1 questions returned 'nothing matches')
| Control: 150-word blocks, clause reader | 14 of 22 | 13 | 7 | 15 | 756 |
(1 questions returned 'nothing matches')
| By clause | 14 of 22 | 10 | 8 | 14 | 546 |
(1 questions returned 'nothing matches')
| By clause, with its title | 13 of 22 | 11 | 8 | 13 | 506 |
(1 questions returned 'nothing matches')

## By rule, all four documents: position of the quoted passage

| Rule | Cites | As today: 150-word blocks | Control: 150-word blocks, clause reader | By clause | By clause, with its title |
| --- | --- | --- | --- | --- | --- |
| B239-01 | paragraph 34 | 2 | 2 | 2 | 2 |
| B239-02 | paragraph 34 | not found | not found | not found | not found |
| B239-03 | paragraph 37 | not found | not found | not found | not found |
| B239-04 | paragraph 33 | not found | not found | not found | not found |
| B239-05 | paragraph 36 | 1 | 1 | 3 | 3 |
| B239-06 | paragraph 36 | 1 | 1 | not found | not found |
| B239-07 | paragraph 36 | 3 | 3 | 3 | 2 |
| B239-08 | paragraph 40 | not found | not found | 6 | 2 |
| B239-09 | paragraph 43 | 5 | 5 | 1 | 3 |
| B239-10 | paragraph 41 | 1 | 1 | 1 | 1 |
| B239-11 | paragraph 42 | not found | not found | not found | not found |
| B239-12 | paragraph 44 | 4 | 4 | 5 | 4 |
| B239-13 | paragraph 50 | 1 | 1 | 1 | 1 |
| B239-14 | paragraph 25 | 1 | 1 | 1 | 1 |
| B239-15 | paragraph 53 | not found | not found | not found | not found |
| B239-16 | paragraph 53 | not found | not found | not found | not found |
| B239-17 | paragraph 56 | not found | not found | not found | not found |
| B239-18 | paragraph 67 | not found | not found | 1 | 2 |
| B239-19 | paragraph 30 | not found | not found | not found | not found |
| B239-20 | paragraph 27 | 3 | 3 | 1 | 1 |
| B239-21 | principle 11 | not found | not found | not found | not found |
| B239-22 | paragraph 29 | not found | not found | not found | not found |

## Quotes that no single piece holds in full

- As today: 150-word blocks: 1 B239-02
- Control: 150-word blocks, clause reader: 1 B239-02
- By clause: 0 
- By clause, with its title: 0 
