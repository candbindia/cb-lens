# C&B Lens: history and how to use it

Newest changes are at the top. "Admin" means only people with the Admin role see it.

## 6. New look
| Change | How to use it |
|---|---|
| One top bar | The side menu is gone, so tables get more width. Search is always in the bar (Ctrl + K) |
| Home chart | Companies by incorporation year. Click a year, or use the arrow keys and Enter, to list its companies |
| Active filters | Every filter that is on, ranges included, shows above the list. Click one to remove it, or **Clear all** |
| Compare page | One row per measure instead of cards. Losses run left of a zero line in company vs company |
| IPO pipeline | Counts have bars on one shared scale. Click one to filter |
| Typeface | Anek Tamil, included with the app (free licence in web/src/fonts/OFL.txt) |
| Change the colour | `--h` in web/src/app.css, then rebuild (see README.md) |

## 5. Listed IPO cards and company comparison
| Change | How to use it |
|---|---|
| IPO detail card | IPO → Listed IPOs → click a row. Shows issue size and P/E against similar listings, merchant banker and similar-sized listings |
| Company record on the card | Appears when the listing is linked to a company. **Open full profile** or **Compare** |
| Whole sector is the default | Open a company → **Compare with sector** |
| Company vs company | On the compare page → **One company** → type a name or CIN, or pick a close peer |
| Fixes | Sign out icon shows properly; a failed load shows the error instead of endless loading bars |

## 4. Sector comparison page
| Change | How to use it |
|---|---|
| Seven measures against the sector | Revenue, net profit, profit margin, EBITDA margin, employees, age, equity raised, each with median and rank |
| Narrow the comparison | Choose Sector or Sub-sector, tick its district, or similar revenue (half to double) |
| Closest peers side by side | Bottom of the page. Likely competitors, not confirmed ones |
| Too few figures | With fewer than five companies, no median is shown |

## 3. Upload screen, checks and undo (Admin)
| Change | How to use it |
|---|---|
| Upload a newer file | Admin → Upload data → pick one .xlsx (master, funding or IPO) → read the preview → **Load** |
| Checks in the preview | Unreadable cells, figures turning blank or changing more than tenfold, repeated rows, a file loaded before |
| Wrong format | Files with missing columns or empty sheets are refused |
| Undo last upload | Admin → Upload data → **Undo last upload**. One step back only; keeps your team's later changes. Not offered after a command-line load |

## 2. Listed IPOs
| Change | How to use it |
|---|---|
| SME and Mainboard listings, all India | IPO → Listed IPOs → All, SME or Mainboard |
| Filters | Left panel: year, sector, location, banker, exchange, IPO size and P/E ranges, and more |
| Sorting | Click a column heading |

## 1. New data and company list
| Change | How to use it |
|---|---|
| Updated master, funding and IPO files | Loaded by Upload data or the command line (see README.md) |
| Funded companies not in the master | Added and marked "Funding file" |
| Equity raised | Filter under Money, column under **Columns** |
| Blank option on revenue and equity | Tick **Blank** to include companies with no figure |
| Delete a team column (Admin) | Companies → **Columns** → **Delete** |
| Esc | Goes back one step |

## 0. First version
| Feature | How to use it |
|---|---|
| Search | Top bar, or press Ctrl + K or / |
| Filters and saved views | Companies → left panel; **Save view** keeps a set of filters |
| Charts | Insights. Click a bar to filter |
| Company profile | Click a company name. Edit details there; History tab can undo an edit |
| Team columns | Companies → **Columns** → Add a team column |
| Export | Companies → **Export to Excel** (needs export permission) |
| IPO pipeline | IPO → Pipeline. CODISSIA companies screened with your rules |
| People and IPO thresholds (Admin) | Admin |

## Running it (Windows PowerShell)
From `D:\CB\cb-lens\backend`, with `$env:DATABASE_URL` set as in your setup:

    $env:AUTH_MODE="local"
    .\.venv\Scripts\python -m uvicorn app.main:app --port 8000

Open http://127.0.0.1:8000.

To install a new zip: press Ctrl+C in the server window, extract the zip over `D:\CB\cb-lens`,
start the server again, then press Ctrl+F5 in the browser. Without the restart, new features answer "Not Found".

## Not done yet
- Funding rounds, investors and founders are loaded but not shown on any screen.
- Not online: it runs on one computer. Real Supabase and hosting are untested.
- Company logo not added.

## Adding to this log
Add new changes as a new numbered section at the top.
