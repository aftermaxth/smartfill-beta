# SmartFill Beta

**Fill out job applications in seconds. You stay in charge of every one.**

SmartFill is a free Chrome extension that types your saved details into job applications, then checks that each answer stuck. It handles the boxes normal autofill misses, and it never presses Submit.

Built by [aftermaxth](https://github.com/aftermaxth).

### [Download the beta](https://github.com/aftermaxth/smartfill-beta/releases/latest/download/SmartFill-Beta.zip) · [Try the demo](https://aftermaxth.github.io/smartfill/) · [Report a problem](https://github.com/aftermaxth/smartfill-beta/issues)

![SmartFill ready to fill 11 answers on a practice application](images/ready.png)

## Why you'll like it

- **Type your details once.** They stay in Chrome on your computer.
- **It handles awkward forms.** Search-as-you-type menus, split dates, sliders, toggles and multi-page applications.
- **Bring your own AI, or none.** Claude, ChatGPT, Gemini or another AI can draft the longer answers.
- **You have the final say.** You read the form and press Submit yourself.
- **Secrets are left alone.** It skips passwords, ID numbers, card numbers and one-time codes.

## New in this beta

- Your AI can read several applications in one go.
- A linked AI can fill without asking each time, if you turn that on. It is off by default.
- Many fixes for dates, phone numbers, dropdowns and name boxes.
- A skill that walks your AI through the whole search: finding jobs, filling forms, tracking and follow-ups.

## Let your AI set it up

Paste this into Claude Code, Gemini CLI, Codex or another AI that can run commands:

```
Clone https://github.com/aftermaxth/smartfill-beta into a permanent folder on my computer, read AGENTS.md, and help me set it up one step at a time.
```

It does the setup it can and walks you through the Chrome part, which only you can do. AI assistants: start with [AGENTS.md](AGENTS.md).

## Install it yourself in about 5 minutes

1. [Download the zip](https://github.com/aftermaxth/smartfill-beta/releases/latest/download/SmartFill-Beta.zip) and unzip it somewhere it can stay, such as Documents.
2. Already have SmartFill from the Chrome Web Store? Turn it off first at `chrome://extensions`.
3. Open `chrome://extensions` and turn on **Developer mode** at the top right.
4. Press **Load unpacked** and pick the folder `1 SmartFill extension`.
5. Pin SmartFill Beta, open its side panel and add your details under **My info**.
6. Try it on the [practice application](https://aftermaxth.github.io/smartfill/try.html), a made-up company.

That's all you need. To connect your AI or add the skill, follow parts 2 and 3 of [START HERE.txt](START%20HERE.txt).

![SmartFill after filling the practice application](images/filled.png)

## What's inside

| Folder | What it does |
| --- | --- |
| `1 SmartFill extension` | The Chrome extension |
| `2 Chat link` | Optional: connects an AI app on your computer to SmartFill |
| `3 Skill` | Optional: teaches your AI the whole job application process |

## Good to know

This is a test version, so read every form before you submit it. It doesn't update by itself: new versions appear under [Releases](https://github.com/aftermaxth/smartfill-beta/releases). The chat link has only been tried with Claude apps so far, so reports from other AI apps are very welcome.

Found a bug? [Open an issue](https://github.com/aftermaxth/smartfill-beta/issues) with the job link, the question, what it typed and what it should have typed. Issues are public, so leave out your personal details.

Want the stable version? It's in the [Chrome Web Store](https://chromewebstore.google.com/detail/smartfill/bfbbhglppelhiagpaddmbhmiecmndpah), and the source code is in [aftermaxth/smartfill](https://github.com/aftermaxth/smartfill).

[Privacy](PRIVACY.md) · [Credits](CREDITS.md) · [MIT License](LICENSE)
