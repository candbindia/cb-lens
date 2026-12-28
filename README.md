# C&B Lens

A private web app over the Tamil Nadu company database: search, filters, charts, company profiles,
team editing with history, custom columns and an IPO screen built on the CODISSIA workbook.

## What has and has not been tested
Tested on a local database holding both of your files, in a real browser with two users.
**Not tested: a real Supabase project, and hosting on a server.** The Supabase login code was tested
against a stand-in that imitates Supabase's login service.

## Try it on your own computer (Windows, PowerShell)
You need Python 3.11+ and PostgreSQL 15+ (Docker, or the Windows installer from postgresql.org).
Node.js is only needed if you change the screens: they are already built in `web/dist`.
These steps were tested on Linux, not on Windows.

1. Database, with Docker:

       docker run -d --name cbci-db -e POSTGRES_PASSWORD=localonly -p 127.0.0.1:5432:5432 postgres:16

   With the Windows installer instead, use the password you chose there in step 2.
2. Unzip, open PowerShell in the `backend` folder, and set:

       $env:DATABASE_URL="postgresql://postgres:localonly@127.0.0.1:5432/postgres"
       $env:AUTH_MODE="local"

3. Install and load your files (about a minute). Use the *fixed* CODISSIA workbook:

       py -m venv .venv
       .\.venv\Scripts\python -m pip install -r requirements.txt
       .\.venv\Scripts\python load.py --admin you@yourfirm.com --master "C:\path\TN master.xlsx" --codissia "C:\path\CODISSIA fixed.xlsx"

4. Choose your local password, then start:

       .\.venv\Scripts\python set_password.py you@yourfirm.com
       .\.venv\Scripts\python -m uvicorn app.main:app --port 8000

5. Open http://127.0.0.1:8000. Next time, repeat step 2 and the last command of step 4.

To add a test teammate in local mode, use Admin > People in the app.
On macOS or Linux, use `export NAME=value` and `python` in place of the lines above.
To rebuild the screens after a change: `cd web`, `npm ci`, `npm run build`.
Local mode refuses to run against a remote database.

## Connect Supabase (you do this; nothing in your account has been changed)
1. Create a project (a region in India keeps it quick).
2. Authentication settings: **turn off public sign-ups**.
3. Authentication > Users: add each person with a password, with the email marked confirmed.
4. Copy the *session pooler* connection string, the project URL and the publishable key.
5. Set `DATABASE_URL`, `AUTH_MODE=supabase`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`.
6. Run `load.py` as above, with your own email as `--admin`.
7. In the app, Admin > People: add the same emails. Someone with a Supabase login who is not on this list gets nothing.

The tables live in a schema called `cbci`, which Supabase's public API does not expose. Do not add it to
the exposed schemas.

## Putting it on a server
`Dockerfile` builds one service that serves both the screens and the API. Use HTTPS (most hosts give it
to you), set the four variables there, and keep the address private to the team.

## Uploading newer data files
**In the app:** an Admin opens Admin → Upload data, picks one file, reads the preview (counts, warnings, repeated rows) and presses Load.
For funding and IPO files you choose whether the file adds to the list or replaces it. The command line below always replaces.
**Undo last upload** puts the data back as it was, leaving anything your team changed since. It reaches back one upload only, and is not
offered after a load made from the command line.

**From the command line** (same code):
Run from the `backend` folder, with `DATABASE_URL` set. Back up the database first:

    pg_dump -Fc -d "$env:DATABASE_URL" -f before-load.dump

Then see what would change, without saving anything:

    .\.venv\Scripts\python load.py --check --master "C:\path\master.xlsx" --funding "C:\path\funding.xlsx" --ipo "C:\path\ipo.xlsx"

If the counts look right, run the same line without `--check`. Each file is optional.
- Master: matched on CIN. Fields your team edited are kept; differences appear under Admin.
- Funding: replaces the earlier funding data. Companies that have a CIN but are not in the master are added, marked "Funding file".
  Equity raised on a company comes from the file's "Total equity funding" column.
- IPO: replaces the earlier listing table (SME and Mainboard, all India). Shown under IPO → Listed IPOs. No screen shows funding rounds or investors yet.

## Things to know
- **Export off does not mean data cannot be copied.** Anyone who can sign in receives the company list,
  including financials, in their browser. Emails and addresses are only sent when a profile is opened.
- The browser keeps a copy of the list so it opens fast. **Signing out wipes it.** On shared computers, sign out.
- Financials in the master file are one year only. The "rough screen" is a pointer, not an eligibility verdict.
- IPO rules mirror your workbook. Check them against current SEBI and exchange rules before advising a client;
  thresholds are editable under Admin.
- Check that your Tracxn licence allows this use of the data.
- Back up the database (Supabase has backups on paid plans; check yours).

## Tests
`tests/` holds the checks used to build this. They expect a throwaway local database on port 5433 and test
logins, so do not run them against real data.

## Listed IPOs and comparisons

- **IPO → Listed IPOs:** click a row for that listing's card: issue size and P/E against its sector, merchant banker, similar-sized listings, and the company's financials where it is in the database.
- **Compare with the sector in detail** and **Compare with a company** (company page): the whole sector by default, or its sub-sector. **One company** puts two companies side by side. Esc goes back one step.
