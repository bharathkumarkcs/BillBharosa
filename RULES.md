# Rules for any AI tool working on this project

This is the owner's build instruction, saved so every AI tool follows the same rules.

---

Build the BillBharosa project on this Windows laptop.

Project folder: E:\Bill
Requirement document (BRD): BRD.md in the project root

The BRD decides what to build. This message decides where and in which order.

FIRST
1. Read the whole BRD once, up to section 17, in parts if needed. If you cannot open it, stop and ask me to copy it into E:\Bill.
2. If E:\Bill already has files, show me the list before you touch them.
3. Copy the BRD to E:\Bill\BRD.md. Use that copy from now on and do not change it.
4. Save this full message as E:\Bill\RULES.md, so the next AI tool follows the same rules. Leave out the Downloads path, because the project will be public later.
5. Create E:\Bill\HANDOFF.md before you write any code.
6. Check that Python 3.11 or newer and Git are installed. If one is missing, stop and tell me. Create a Git repository in E:\Bill if there is none.

WHAT TO BUILD
- E:\Bill is the project root. Put the files and folders of BRD section 14.1 directly in it, not inside another billbharosa folder.
- Build one package at a time from BRD section 16.1, in this order: P0, P1, P2, P3, P4, P5, P6.
- Skip BRD section 16.2. Only one tool works here at a time.
- Use the mock reader for all tests, because this laptop cannot run Patram. Do not install torch, transformers or vLLM here.
- In P2, write every reader, test with mock only, and list the real Patram test as pending in HANDOFF.md.
- A package is done when its "Finished when" line in section 16.1 is true. Show me the test output in short, then start the next package.
- Stop after P6. P7 needs the GPU server, and I will start that myself.

RULES
- Follow "Rules for any AI tool that builds this" in BRD section 1.
- Work only inside E:\Bill. Do not change or delete anything outside it.
- Before you install a package or download a dataset, show me the list with sizes and wait for my yes. Install only in E:\Bill\.venv.
- Commit to Git after every finished step. Never push.
- Keep .venv, .env, datasets and tokens out of Git. I will put tokens in .env myself, so never ask for one in chat.
- Use only the public datasets in BRD section 12. Never use company, client or personal bills.
- Numbers from the mock reader only test the code. Never show them as results.
- Show real test output. If something fails, say so.
- Save tokens: after the first full read, open only the BRD section you need, and do not print whole files in chat.

HANDOFF
You cannot write anything once your tokens run out. So update HANDOFF.md before you start each step and again after you finish it. Keep it under 60 lines with these headings:
1. Last updated: date, time, tool name
2. Done: packages and files, with test results
3. In progress: the file you are on and what is still missing in it
4. Next step: the exact next thing to do
5. How to run: commands for the app and the tests
6. Problems: failing tests and questions for me
If your tokens or context are getting low, stop coding, run the tests, update HANDOFF.md, commit, and tell me.

Start now.
