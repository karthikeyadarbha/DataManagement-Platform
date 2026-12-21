# Test: reading the data element register from its PDF

Run 2026-12-20, leaving both PDFs as they are. Reader: pdfplumber 0.11.8 (MIT).

**Result: the rows and values can be read; the exact word spacing cannot, reliably.**

- Both versions: 25 of 25 rows, every value right when spacing is ignored.
- The original v1.0 upload read no rows on the first run: its narrow columns break words,
  including the IDs, across lines. One general fix to the ID cell solved that.
- No single rule for broken words suits both layouts: the simple one is exact on v1.1 and
  wrong in 24 cells of v1.0; rejoining helps v1.0 (7 wrong) and harms v1.1 (6 wrong).
- Comparing v1.0 with v1.1 with spacing ignored flags exactly the two changed rows.

## Reading the register table (25 rows in the answer key)

| PDF | How | Rows found | Cells right, spacing ignored | Cells right, spacing too | Doubts raised | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| Original upload, v1.0 | Line breaks as spaces | 25 of 25 | 148 of 150 | 126 of 150 | 18 | 0.4 |
| Original upload, v1.0 | Broken words rejoined | 25 of 25 | 148 of 150 | 143 of 150 | 0 | 0.5 |
| Corrected, v1.1 | Line breaks as spaces | 25 of 25 | 150 of 150 | 150 of 150 | 0 | 0.4 |
| Corrected, v1.1 | Broken words rejoined | 25 of 25 | 150 of 150 | 144 of 150 | 0 | 0.5 |

## Cells that differ, broken words rejoined: 13

- Original upload, v1.0, CDE-004, definition (different words):
  - key: Government-issued tax ID (EIN/PAN/TIN) [C1]; masked for general analysts.
  - read: Government-issued tax ID (EIN/PAN/CIN/TIN); masked for general analysts.
- Original upload, v1.0, CDE-007, definition (spacing only):
  - key: Current compliance state ( VERIFIED , PENDING , EXPIRED , RESTRICTED ).
  - read: Current compliance state (VERIFIED, PENDING, EXPIRED, RESTRICTED).
- Original upload, v1.0, CDE-010, definition (spacing only):
  - key: Assessed suitability tier ( CONSERVATIVE , BALANCED , GROWTH , AGGRESSIVE ).
  - read: Assessed suitability tier (CONSERVATIVE, BALANCED, GROWTH, AGGRESSIVE).
- Original upload, v1.0, CDE-011, definition (different words):
  - key: Employee ID of the primary banker assigned to manage the client portfolio. The assignment of a banker to a Private Banking client is RESTRICTED-PRIVATE-VIP. [C2]
  - read: Employee ID of the primary banker assigned to manage the client portfolio.
- Original upload, v1.0, CDE-017, definition (spacing only):
  - key: Borrower adherence to financial covenants ( IN_COMPLIANCE , BREACH , WAIVED ).
  - read: Borrower adherence to financial covenants (IN_COMPLIANCE, BREACH, WAIVED).
- Original upload, v1.0, CDE-019, owner (spacing only):
  - key: Head of Product Management
  - read: Head of ProductManagement
- Original upload, v1.0, CDE-025, definition (spacing only):
  - key: Rolling 30-day weighted DAMA data quality score (0–100%).
  - read: Rolling 30-day weighted DAMA data quality score (0– 100%).
- Corrected, v1.1, CDE-001, owner (spacing only):
  - key: Head of Client Operations
  - read: Head of ClientOperations
- Corrected, v1.1, CDE-004, owner (spacing only):
  - key: Head of Client Operations
  - read: Head of ClientOperations
- Corrected, v1.1, CDE-010, owner (spacing only):
  - key: Head of Private Wealth Advisory
  - read: Head of Private WealthAdvisory
- Corrected, v1.1, CDE-011, owner (spacing only):
  - key: Division Sales Operations Lead
  - read: Division SalesOperations Lead
- Corrected, v1.1, CDE-020, owner (spacing only):
  - key: Head of Cash Management
  - read: Head of CashManagement
- Corrected, v1.1, CDE-021, term (spacing only):
  - key: Assets Under Management
  - read: Assets UnderManagement

## v1.0 against v1.1, both read from the PDF, spacing ignored

Rows that changed: CDE-004, CDE-011. The documented changes to the register are C1 (CDE-004) and C2 (CDE-011).

## The corrected PDF's rows against the glossary

- term: 25 of 25 the same
- owner: 25 of 25 the same
- definition: 23 of 25 the same; differ: CDE-004, CDE-011

CDE-004
  register: Government-issued tax ID (EIN/PAN/TIN) [C1]; masked for general analysts.
  glossary: Government-issued tax ID (EIN/PAN/TIN); masked for general analysts.

CDE-011
  register: Employee ID of the primary banker assigned to manage the client portfolio. The assignment of a banker to a Private Banking client is RESTRICTED-PRIVATE-VIP. [C2]
  glossary: Employee ID of the primary banker assigned to manage the client portfolio. The assignment of a banker to a Private Banking client is RESTRICTED-PRIVATE-VIP.
