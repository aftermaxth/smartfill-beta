# Routes: which tool fills the form

Pick one at step 2, and per form at step 20. Go down the list until one fits. Labels like [Live] are explained in references/scenarios.md.

**Which one is for you?**
- Phone, or no Chrome: E today.
- Chrome, and you do not want to install more than the extension: C. This is also the one for an AI in a browser tab (claude.ai, ChatGPT, Gemini): the chat link does not run there.
- Chrome on a computer with an AI app that can use MCP servers (Claude Desktop, Claude Code, Gemini CLI, Codex, the ChatGPT desktop app, OpenCode), and someone is fine with a one-time setup of about four steps: B.
- The same, with the newest build from the source code: A.

Not sure: start with C. It needs only the extension, and B can follow later.

| Route | You need | Speed | Who types the contact details |
|---|---|---|---|
| A Batch | Chat link whose read tool takes "urls", SmartFill built from the newest source (see below, the number does not show it), "Let my chat AI fill without asking me each time" ticked | 12 forms in one read (24 with two workers), one answer call | SmartFill |
| B One at a time | Chat link, any SmartFill from the store | one form in front at a time, the person presses Fill | SmartFill |
| C Copy and paste | SmartFill without the chat link | slow | SmartFill |
| D Browser tool | No SmartFill, but a browser tool such as Claude in Chrome | slow and long | the AI, from the profile |
| E By hand | Only the person and a browser | slowest | the person, from your sheet |

**Tell the builds apart by what they can do, not by the number.** The store build seen on 2026-12-25 was 3.4.0: no "urls", no stored resume, no filling without asking. The newer source build still calls itself 3.4.1, and its link 3.4.0. [Live, code]

**A trap:** a new link with an old extension offers "urls" but the old panel does not know it and may answer with the tab in front. So always compare company and role in the answer with what you asked for. [Code]

## Route A
1. Read with "urls": at most 12 at a time is the size that worked best. Plain addresses only: nothing after "?", no "embed" links. It opens only Greenhouse, Lever, Ashby, Workday, SmartRecruiters and iCIMS addresses. Anything else: the person opens it, then route B.
2. **Reading already fills**: My info and the stored resume go in while you write. So read only approved forms.
3. Send all answers in one call with "remember": false. Otherwise answers for one company come back on the next form.
4. Consent, signature and self-identification answers still wait for the person in the panel.
5. Do not open a batch posting in another tab while it runs. SmartFill may take that tab for the application.
6. Workers: 10 to 12 forms each, 2 at most. Starting a worker costs more than its forms. references/worker.md has the text to give them.

## Route B
1. The person opens the form and the side panel, not the popup.
2. Read, write, check with lint_answers.py, send. The panel shows "Check before filling". The person presses Fill.
3. The call waits up to a minute. After that the answers stay in the panel. Do not send them again.
4. The person attaches the resume. Then the next form.

## Route C
In the panel under "Left for you", **Ask a chat AI** copies the open questions and the posting. The person pastes it here. Reply with the answers in the form it asks for, and they paste that on the panel's main page. The button is hidden while a chat is linked, and when only uploads are open.

## Route D
1. Name, address, phone and email come from the profile. The yes to the posting covers typing them.
2. One form at a time. Fill boxes top to bottom. For lists that load as you type: type, wait for the list, pick. Text without a pick is not an answer.
3. Read every box back from the page.
4. Never press the last button. On a page with only one button, look at its words first: "Save and submit" is a submit.
5. Uploads often do not work from a browser tool. Give the person the full path of the file.

## Route E
Make one answer sheet per form: question, answer, box type, in the order of the page, essays with their length. Contact details too, as they are in the profile. The person copies, you check a list of what is still open.

## Setting up SmartFill
**This is the beta copy of the skill.** It came with a folder named "SmartFill Beta" (the zip) or "smartfill-beta" (a clone of https://github.com/aftermaxth/smartfill-beta). Use the extension and the chat link from that folder, not the ones from the Chrome Web Store or the main SmartFill repo: the beta link accepts only the beta extension. Ask where that folder is. "AGENTS.md" there has the same steps for an AI, "START HERE.txt" for people. The beta can do route A: it reads "urls" and can fill without asking, once they tick that.
1. Extension: they type chrome://extensions in the address bar, turn on Developer mode, press Load unpacked and pick the folder "1 SmartFill extension". A SmartFill from the store: turn it off there first, two copies would fill the same form. Then they fill in My info.
   - Find it again: the puzzle piece at the top right of Chrome, then the pin next to SmartFill.
   - The side panel is the tall strip on the right of the page. The popup is the small window under the icon. Use the panel: the code box and the checks are only there.
   - An address such as chrome://extensions does not open from a link. Type it in the address bar.
   - Route C and "one form by hand" need nothing below this line.
2. Practice application, a made-up company: https://aftermaxth.github.io/smartfill/try.html . Use it for steps 3 and 4.
3. Chat link: the folder "2 Chat link", needs Node 18 or newer (a free program from nodejs.org that runs the link). Add it to the AI app with the line for that app in references/ai-apps.md, with the full path of the beta folder in the place of "<folder>".
   Installing software is the person's decision: say what it does and ask.
4. No ID is needed: the beta link already knows the beta extension.
5. The link listens on port 47321 of this computer. Never stop the program on that port: it may be the link of another chat.
