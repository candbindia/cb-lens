# C&B Lens: history and how to use it

Newest changes are at the top. "Admin" means only people with the Admin role see it.

## 27. Passwords and people, inside the app
- **Forgot password?** on the sign-in page asks the Admin, who sees it in the app within a minute. The page answers the same whether or not the email has an account.
- **Admin > People** adds a person, gives a new password and deletes a person, without opening Supabase.
- A password from the Admin is shown once, works for 24 hours, and only lets the person choose their own. Anyone signed in with the old one is out.
- Deleting a person removes their login, private lists and private views. Their edits, the history and shared views stay. The email must be typed to confirm, and nobody can delete themselves.
- **Latest changes** lists who added, helped or deleted whom. Never a password.
- Online this needs `SUPABASE_SECRET_KEY` in Railway. It stays on the server. Without it, People works as before.
- If Supabase doesn't answer, nothing is changed in the app either.
- `backend/app/people.py` does it. `tests/test_people.py` checks it, with a stand-in for Supabase.

## 26. Motion between pages
- Opening a company, a comparison or a list slides in from the right. Going back slides in from the left. Another menu page rises gently.
- It takes a quarter of a second and nothing waits for it. Filters, sorting, typing and tabs don't move.
- It is off for anyone who has turned off animations on their computer.
- `App.svelte` does it, with no extra library. `tests/test_motion.py` checks it.

## 25. Ask, part 3: answers as well as lists
- Four kinds of question now get an answer, with the companies behind it listed below: **which is biggest** ("biggest sector in Chennai"), **how many** ("how many hospitals in Madurai"), **typical or total** ("average revenue of textile companies in Erode") and **this one or that one** ("Erode or Tiruppur in textile", up to four).
- Where a question has two right answers, by number and by revenue, both are said.
- It says what isn't counted, when one giant company makes up most of a total, and that Chennai may be incomplete.
- "Typical" is the middle company. The average is shown beside it.
- Pressing a bar or a place lists its companies. Changing a filter changes the answer.
- Fixed: a word that neither the app nor the AI understood could vanish when the word beside it was understood. Each word is now checked, and shown as Left out.
- Too-wide kinds of business are split: paper, packaging and printing; hospitals, diagnostics and healthcare; schools, colleges, training and education; steel and metals; advertising, films and media. The narrow word finds only that kind, the wide word (healthcare, education, metals, media) finds them all.
- Growth and trends can't be answered, because each company has figures for one year only. It says so.
- `web/src/lib/answer.js` reads the question and works the answer out in the browser. `web/src/parts/Answer.svelte` draws it. `tests/test_answers.py` works every number out again in the database.

## 24. Ask, part 2: AI for the harder questions
- When the app can't read all of a question, Groq reads it. It gets the question, the names of the filters and the choices in your team columns. Never a company.
- The part the app can read shows at once. The AI only fills the gaps, and the app's own reading wins. The box says **Read by AI, please check** and what each phrase was read as.
- Not sent: simple questions, "why" questions, "not in…", and things no filter has, such as growth or employees.
- `backend/app/asking.py` asks and checks the answer. `web/src/lib/askai.js` puts it together with the app's own reading.
- Settings: `GROQ_API_KEY` turns it on. Optional: `AI_PER_PERSON` (30 a day), `AI_MODEL`, `AI_URL` (any service that speaks the same language as OpenAI's).
- `cbci.ask_day` counts questions per person per day. The questions themselves are not kept.
- New filters: **Net profit** and **Authorised capital**, also in questions. Authorised capital can be a column.
- “Near Salem” is read by the app itself: the district and the ones next to it.
- `tests/test_ask_ai.py` uses a stand-in for the AI. `tests/try_groq.py` asks the real one.

## 23. Ask in the search box, part 1: no AI
- Type a question such as "textile companies in Erode above ₹50 Cr" in the search box and press Enter. It becomes filters, which you see and can change. Names still come first.
- It knows districts and towns (also Kovai, Trichy, and small spelling mistakes), about 65 kinds of business, amounts, years, profit or loss, status, company type, IPO screen, order, and your team's own choices.
- What it can't filter by, such as "fast-growing", is shown as **Left out**. A question that isn't a list says so and leaves your list alone.
- New filter **What they do**: finds companies by tag or by a word in the name. Each tag and word can be switched off. The table says "Found by" where only the name matched.
- Everything happens in the browser. Nothing is sent anywhere.
- `web/src/lib/topics.js` holds the kinds of business, one line each, so more are easy to add. `web/src/lib/ask.js` reads the question. `tests/test_ask.py` checks 86 questions.

## 22. Nightly backup (comes in its own zip)
- GitHub copies the online database every night at about 2 am, loads the copy into an empty database to prove it works, locks it with a passphrase, and keeps it under Actions.
- `setup-nightly-backup.ps1` makes a login that can only read, and hands you the two secrets for GitHub. `test-backup.ps1` opens a backup on your PC, and can put it online after a disaster.
- A backup that fails, or holds far fewer companies than the app, shows as failed.
- Files: `.github/workflows/backup.yml`, `.github/backup.sh`.

## 21. Playground, part 2: filters, counts, Excel and the main data
- **Filters** beside your list, from its own columns and from the app. Each choice shows how many rows it gives, such as how many want funding.
- A column with a few answers that come back gets tick boxes, an amount gets From and To. Everything else, notes too, is found with **Find in this list**. "Funding, IPO advice" in one cell counts for both.
- **Export** gives an Excel file of the rows on the screen: your columns, your notes, and what the app has today. Amounts are in ₹ Crores. It needs the export right.
- **Add to main data** (Admins) opens the same Check and save as an import. The whole list is checked, not only the filtered rows. What isn't settled, or has no CIN and isn't in the app, stays out. It can be undone. Your notes stay private.
- A company with too few figures, or below the limits, now says "No result" for the IPO screen.
- `web/src/lib/play.js` holds the filters.

## 20. Playground, part 1: your own lists, with notes
- **Playground** in the menu is for lists only you can see. Your team can't open them in the app, Admins neither. Nothing there changes the main data.
- After Find the companies, **Where should this list go?** offers Keep in Playground (everyone) or Save to the main data (Admins).
- It keeps every company and every column, also those with no CIN or no name. Empty rows and total rows are left out. Up to 10 lists each.
- The table shows your list beside the app's figures of today, largest first. **More** chooses the columns, renames or deletes the list.
- Click a company for both sides, a private **note** that saves itself, and to settle "Not sure" or change the company.
- Saving a company no longer shows the old values for a moment first.
- `backend/app/playground.py` holds it, `tests/test_playground.py` checks it. Two new tables, `cbci.play_list` and `cbci.play_row`, are made by themselves when the app starts.

## 19. Import any list, part 3: check and save
- **Next: check and save** shows every change, old value and new, before anything is saved.
- **Keep ours** (the usual choice) only fills in blanks and adds new companies. **Use the list's** also replaces different values.
- Either way: a blank never erases, a company's legal name never changes, and what your team typed stays. With "Use the list's", the list's value for those goes to Differences, team columns included.
- Revenue, profit, EBITDA and their year move together. Older figures, figures without a year, and a part of a newer year don't replace ours. A rounded ₹12.4 Cr counts as the same as our exact figure.
- New emails are added to ours. Amounts more than ten times off are pointed out, because that often means the wrong unit.
- New companies need a CIN and a name. Year started and type come from the CIN if the list doesn't give them; the status is "Not known" unless the list has it.
- Rows that aren't saved can be downloaded with the reason.
- **Undo last upload** takes back the whole list, and leaves anything your team changed since. As before, only the latest upload can be undone.
- The next list with the same columns starts with the same matches.
- `backend/app/saving.py` does the saving, `tests/test_saving.py` checks it. A new table `cbci.import_match` is made by itself when the app starts.

## 18. Import any list, part 2: find the companies
- After matching columns, **Next: find the companies** sorts the list into: Already have, New, Not sure, Rows disagree, New without a CIN, and Outside Tamil Nadu.
- A CIN decides. Without one, a name counts only when it is the same and the district doesn't say otherwise. Short forms such as Engg, M/s. and K.V.R. are understood.
- Anything less is **Not sure**: pick one of up to five likely companies, search for another, say it is none of them, or leave it out. Every choice can be undone.
- A CIN of ours under a very different name, or our name under another CIN, is asked too.
- When the list has a company twice, rows that agree are put together. If they disagree, you pick the row.
- `backend/app/matching.py` does the finding, `tests/test_matching.py` checks it.

## 17. Import any list, part 1: match columns
- **Any other list** on the Upload page takes any Excel or CSV file of companies, up to 20 MB and 20,000 rows. Admins only.
- The app finds the row with the column names and suggests where each column goes. It says **Sure** or **Please check**, and every suggestion can be changed.
- Amounts need a unit (rupees, lakh, crore). It comes from the column name if written there; otherwise the app asks. A cell such as "12 Cr" keeps its own unit.
- The year of the figures comes from a name such as "Turnover FY25". With several years, the newest is used.
- It shows how each row is read, what can't be read and why, other spellings it understood (Kovai is Coimbatore), and companies listed twice.
- A blank template can be downloaded.
- The open file is kept in the server's memory for two hours, so choose it again after an update.
- `backend/app/imports.py` does the reading, `tests/test_import.py` checks it.

## 16. Faster, and it shows when you are waiting
- **Fewer trips to the database.** Each page asks for everything in one or two questions, where it used to ask 8 to 18, one after another. Saving takes the same few trips however many boxes changed.
- **Pages you have seen open at once** and are checked quietly for changes. They are kept in memory only, and dropped at sign-out and after your own changes.
- **Pointing at a company** starts fetching its page.
- **While you wait:** a moving bar along the top, grey shapes on a new page, the company's name straight away, and a spinner on the button you pressed. None of it shows for very short waits.
- An online database closes lines nobody has used for a while. The app now gets a new one by itself, so the first person of the day doesn't see an error or a long wait.
- The server remembers who is signed in for 30 seconds. A change made under People still works at once.
- `tests/test_speed.py` counts the trips and checks that fast pages never show old data.

## 15. The year of the figures
- **Year of figures** on the Edit and Add company forms, next to revenue, profit and EBITDA.
- If you change a figure but not the year, the app asks before saving. If you change the year but some figures are still the old year's, it asks about those too.
- Revenue, profit, EBITDA and their year stay together. Once your team sets one, a later file can't change only the others. Under Differences, choosing for one settles all four for that company.
- The rough IPO check now works for companies added by hand, and says when only the paid-up capital is missing.

## 14. Ready to go online
- `go-online.ps1` copies the data from this PC to Supabase and checks that both sides match. `backup.ps1` saves a copy of the online data.
- `railway.json` tells Railway how to build and check the app. The steps are in README, "Putting it online".
- **Change password** in the menu under your name, once the app is online.
- The page may now only run its own code and talk to its own server and Supabase.

## 13. Add a company by hand
- **Add company** on the Companies page. Only the name and CIN are needed. The year and type are filled in from the CIN.
- A CIN that is already in the list is refused, with a link to that company. A similar name only warns.
- Everyone can add. Only an Admin can remove, and only a company that hasn't come in with a file yet.
- A later master file with the same CIN updates that company. Your team's values stay, and clashes go to Differences.
- A CODISSIA company with the same name that was not linked to a company page is linked on its own.
- Fixed: a company with no profit figure was told its margin is in the lowest quarter of its sector.
- Fixed: "No financials on record" showed even when there were some figures.

## 12. New look for Compare, Admin and sign-in
- **Compare, one company:** two companies face each other, one row per figure. The higher one is bold. A loss is striped red. Below: a short summary in words, and both IPO checks. **Swap sides** turns them round.
- **Compare, whole sector:** same figures as before, in the new style.
- **Admin** is five pages: Upload data, Differences, People, Team columns and IPO rules. A file being checked stays there while you look at another page.
- **Differences** can be settled one by one or all together.
- **Team columns** shows how many companies have each column filled in, and asks before deleting.
- **IPO rules** shows where companies land, marks what you changed, and can put back the defaults.
- Every page now has the new design.

## 11. New look for Pipeline and Listed IPOs
- **Pipeline:** a bar shows how many companies have figures and how many fit a route. Each row shows four checks: ✓ met, ✕ not met, ? not on record, – not needed. Export gives the rows shown, with the checks.
- A company that fits no route is checked against NSE Emerge, the route that asks for the least.
- **Listed IPOs:** the same filters on the left as Companies. Charts for all India sit above the list: listings each year, P/E, cities, sectors and bankers. Click a bar to filter. **Hide charts** leaves only the list.
- Mainboard is blue and SME is orange on every page.
- Both pages remember their filters while the app is open.

## 10. Insights tab, new sidebar, top bar and footer
- **Insights** has its own place in the menu, with the same filters on the left. Click a bar to filter. The blue button opens the matching companies.
- The List and Charts switch is gone. **See insights** on the company list opens the charts for the filters that are on.
- The sidebar opens wide or closes to icons, and remembers your choice. Pipeline, Listed IPOs and your saved views sit in it.
- Top bar: search, changes to review (Admins), and a menu with People and roles, IPO rules and Sign out.
- Footer: whether the app is up to date or offline, and the date of the last file upload made in the app.
- The blue rank bars beside revenue are gone, so company names get more room. A tiny loss shows as −0.008%, not −0%.

## 9. Safer uploads
| Change | How to use it |
|---|---|
| Blank cells | A blank in a master file keeps what you have. Revenue, profit, EBITDA and their date are kept or replaced together |
| Rows that cannot be loaded | The preview lists them with the reason: no CIN, no name, or a CIN that is not valid. Small letters in a CIN are fixed |
| Add or replace | For funding and IPO files choose **More rows for the list** (older rows stay) or **The whole list** (older rows are removed) |
| What will change | The preview lists new rows, changed rows and rows not in the file, up to 100 of each. Master changes show the value now and after loading |

## 8. Filters back on the left
Replaces the market map and the right-hand filter panel from 7.

| Change | How to use it |
|---|---|
| Filters on the left | Always open beside the company list. On a phone, tap **Filters** |
| List and Charts | Switch at the top. Both use the same filters |
| Charts set filters | Click a bar, a year or a square and the filter turns on. Click the bar again to turn it off |
| Yearly chart | Every year since 1975. Arrow keys move between years |
| All earlier charts | Districts, sectors, revenue size, paid-up capital, by district each year, sector by district, profit or loss, active or not, status and team columns |
| Saved views | One button: open, delete or save a view |
| Market page | Removed. The app opens on the company list |
| Company page, peers | Choose which sub-sector to compare by. Peer count, new companies, median margin and share in profit are shown |
| Company page, three-year figures | Full table with growth, margins and debt to net worth. **Edit figures** changes them |

## 7. New design, part 1
Replaces the earlier "new look" (6). Some "how to use it" notes further down describe screens as they were then.

| Change | How to use it |
|---|---|
| Market map | Opens first. Block size is number of companies, darker is higher median revenue. Switch to **Share in profit** |
| Sector and district pages | Click a block or a district square, then **Open this sector** or **Open this district** |
| Side menu | Market, Companies, IPO, Admin. **Sign out** is under your name at the top right |
| Search from any page | Type a name and press Enter to open the first match (Ctrl + K) |
| Company list | Ready-made lists and team views on the left. **All filters** opens every filter on the right |
| Revenue bar in the list | Shows where a company ranks among all with revenue, not the amount |
| Save view, Columns, Export | Buttons above the list. **Show trends** adds four small charts |
| No matches | Names the filter that removes the most and offers to take it off |
| Company page | Opens as a full page instead of a side panel. Esc or **Back** returns to the same place in the list |
| Against the sector | Orange dot is the company, black line the median, blue the middle half of the sector |
| Funding | On the company page when it is in the funding file: rounds, investors, founders. Debt and grants are listed apart |
| Three-year figures | **Edit** → fill them in for any company, not only CODISSIA ones. It then joins the IPO pipeline |
| Editing | Amounts are typed in ₹ Cr. Changed boxes show what they were. If a colleague saves first, you are told and your typing is kept |
| Colours | Green is profit, red is loss, orange marks what to look at |
| Phones | Same screens in one column, menu at the bottom |

## 5. Listed IPO cards and company comparison
| Change | How to use it |
|---|---|
| IPO detail card | Listed IPOs → click a row. Shows issue size and P/E against similar listings, merchant banker and similar-sized listings |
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
| SME and Mainboard listings, all India | Listed IPOs → All, SME or Mainboard |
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
| IPO pipeline | Pipeline in the menu. CODISSIA companies screened with your rules |
| People and IPO thresholds (Admin) | Admin, or the menu under your name |

## Running it (Windows PowerShell)
From `D:\CB\cb-lens\backend`, with `$env:DATABASE_URL` set as in your setup:

    $env:AUTH_MODE="local"
    .\.venv\Scripts\python -m uvicorn app.main:app --port 8000

Open http://127.0.0.1:8000.

To install a new zip: press Ctrl+C in the server window, extract the zip over `D:\CB\cb-lens`,
start the server again, then press Ctrl+F5 in the browser. Without the restart, new features answer "Not Found".

## Not done yet
- Not online: it runs on one computer. Real Supabase and hosting are untested.
- Company logo not added.

## Adding to this log
Add new changes as a new numbered section at the top.
