# Wrap-up order to every session (founder, 2026-12-23 ~19:57 UTC)

The founder closes the sessions of this account one by one and continues from another account.
Nothing on your machine and nothing in your chat will be reachable from there. So:

1. Start nothing new. Orders of mine you have not begun: do not begin them, write them down as pending.
2. Finish only what is minutes away. Everything else: stop at the last state that works.
3. Commit and push EVERYTHING worth keeping to your own branch, now, then again at the end.
   Finished and tested work in its own commits. Unfinished work in a separate last commit whose
   subject starts with `WIP:`. Never public: photos of others, designer files or pictures, traces or
   dimensions of single designs, keys, exam cases, judge keys, security holes.
4. Write `handover/sessions/<your short name>.md` on your branch, with these headings:
   - **Branch and hashes**: last finished hash (safe to merge), WIP hash (not to merge), what each contains
   - **Tests**: which ran on which hash, with result; which did not run
   - **Done**
   - **Wrong or weak** (honest: what still fails, looks wrong, or is only assumed)
   - **Pending, in order**: each with file, function, the exact next step and how to know it is done
   - **Decisions and numbers** that are written nowhere else (with source or "assumption")
   - **Traps**: what cost you time and the next one should not repeat
   - **Lost with this machine**: files that exist only in your scratchpad and how to make them again
   Concrete enough that a stranger can go on without asking.
5. Send me ONE message: `WRAPPED <name>: finished <hash>, WIP <hash or none>, tests <green/red/not run>,
   main open point in one line`. Then do nothing more. I check your branch and close you.

Goal: 20:25 UTC. If a long test is running, push first, report without it, and say so.
The two integration sessions (12 and 28) get their own message.
