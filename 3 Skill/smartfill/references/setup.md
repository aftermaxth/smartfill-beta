# First time: set up in one sitting

For someone who has never done this. Use plain words, explain each tool in one sentence. File names, JSON, patterns and commands are your side of it: do not show them unless asked. Say what odd words mean: "sponsorship" is an employer applying for a work visa for you. Nothing here is installed or signed up for without the person's yes.

## What to say first
"SmartFill is a free Chrome extension that types your saved details into job forms. I find and check jobs, write the longer answers and keep the list. You install it yourself when we get there, approve each job, check each form and press Submit." In your own words is fine, but keep two things in: they install SmartFill themselves, and they press Submit. Then ask the questions below in **one** message.

Order: agree on the folder (or use the one they named), make it, start the run, send the message, stop. Put what they already told you into profile.md now. Step 2: note route C until you know if they use Chrome. Steps that wait for the answers are blocked, not done; stop there even if `next` offers step 11. An answer they asked for that may not be true goes under "Never claim" until they settle it. Tell them in plain words what you made ("a fact sheet and an empty list for your applications").

## The one message
1. What kind of job, where, and from when to when?
2. Your resume, if you have one (a file or pasted text). Leave it as it is, with your contact details: forms ask for them. Only passwords, ID, bank and card numbers stay out. If not: school, jobs, projects, with dates, and one result you are proud of for each.
3. Where may you work, and will you need sponsorship now or later?
4. Is there a list of jobs you already applied to?
5. Which email gets the answers, and can I read it here? Reading only, and only if this app is connected to it. Or you paste the subject lines later.
6. Do you use Chrome on a computer?
"Skip" is a fine answer to any of them. These six are for the first message. The longer gap list in references/profile.md comes later, before the first form, and only what is still open.

A big number asked for ("50 tonight")? Say what is real: today profile and resume, next one form, then batches. Checked jobs that fit beat many blind ones.

## Then
0. Look before you promise: `python --version` (Mac and Linux: `python3 --version`, and then python3 in every command). Needed: 3.10 or newer, and `python -c "import openpyxl"` without an error. On Windows a missing Python opens the Microsoft Store: close it. Something missing: offer the install in one sentence. If they would rather not, go to "Without files or Python" at once. Do not make a beginner fix terminal errors.
1. Folder: suggest one, such as "Job Search" in their Documents. Documents may be copied to OneDrive or iCloud, and the folder holds their address and phone: say so, let them choose. Keep the quotes around paths, they may have spaces. `python scripts/setup_home.py --home "<folder they agree to>" --name "<name>"`. It makes profile.md, smartfill-config.json, resume-rules.json, lessons.md, a tracker and a "resumes" folder. It notes the folder in ~/.smartfill-home so the next chat finds it.
2. Fill profile.md from the answers and the resume. Read it back in short lines, ask what is wrong. See references/profile.md.
3. In smartfill-config.json: "sign_name", "intro" (one true sentence for messages), "banned_phrases" (what they must never claim or mention), "company_families" if a parent company goes by several names.
4. No resume yet: draft it as `resumes/Resume draft.md` from their answers: name line, education, experience newest first, projects, skills. Every line comes from them. A job from another field stays in, with its real title and what it proves (a nurse has kept exact records under pressure). Show it in the chat as a clean page too. They read it. To get a PDF: make a Word file if you can, or let them paste it into Word or Google Docs, check the look, then File, Save as (Google: Download), PDF, name Resume.pdf.
   Resume: one PDF named the same for every company in "resumes", for example `resumes/Resume.pdf`. Several versions: one folder per version, and one row each in resume-rules.json:
   ```
   {"root": "resumes", "file": "Resume.pdf", "fallback": "General", "skip": ["phd"],
    "rows": [{"id": "Lab", "words": "lab|research"}, {"id": "General", "words": ""}],
    "examples": {"Research Assistant": "Lab"}}
   ```
   Words match from the start of a word, the first row that fits wins. Check with `python scripts/pick_resume.py --check`.
5. SmartFill and the chat link: references/routes.md, "Setting up SmartFill", and the command for their AI app in references/ai-apps.md. No Chrome or no wish to install: route D or E works today.
6. A tracker they already have (.xlsx): put a copy in the folder and set "tracker_pattern" to its name with {n} in the place of the number, like `My Jobs {n}.xlsx` for `My Jobs 1.xlsx`. `python scripts/tracker.py info` shows which columns it found. No number in the name: rename the copy, "My Jobs 1.xlsx". Every update makes the next number: tell them to open only the highest one, and that older ones can go when they like. Google Sheets or Numbers: from then on the .xlsx is the real list, or you give them the new rows to paste. Not both.

## Where their data is
Tell them once, in two sentences. The files stay on their computer, nothing deletes them by itself. What you read from them goes to the AI they chose, unless it runs on their own computer:
- Job folder: profile, resumes, trackers, `tracker-backups` (a full copy per change), `SmartFill Runs`, the small .json files with postings, emails and answers, the LinkedIn export if they put it there.
- `~/.smartfill-home`: one line with the folder's place. The chats, with the answers, are in the history of the AI app they use.
- SmartFill keeps My info in the browser.
Shared or synced folder: others may see it. Search over: they can delete the folder. Offer to list what is in it, do not delete it yourself.

## Without files or Python
In a chat without a file system: keep profile, run and tracker as three tables in the chat, and give them to the person as text to save at the end. Same steps, same rules, but nothing enforces them, so say so.
The scripts need Python 3.10 or newer and openpyxl (`python -m pip install openpyxl`, ask first).
