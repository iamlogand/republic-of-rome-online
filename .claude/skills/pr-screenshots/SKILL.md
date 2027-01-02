---
name: pr-screenshots
description: Capture screenshots of a change working in the locally running app, and post them on its pull request. TRIGGER when: asked to screenshot or show a change working in the browser, or to attach screenshots to a PR. DO NOT TRIGGER when: the change has no visible effect in the UI.
---

Show a change working in the real app: put a game into the state the change affects, drive the UI with Playwright, and post the images on the PR.

## 1. Run the app

Follow `docs/setup-development-environment.md`, with `TEST_ENDPOINTS_ENABLED=True` in `backend/.env`. That turns on the `/api/test/` endpoints below and the Debug Tools button on the game page. They are off in production.

Open the frontend at `http://127.0.0.1:3000`, not `localhost`, so it shares cookies with the backend at `127.0.0.1:8000`.

If the branch adds a migration, give it its own database and point `DATABASE_URL` at it in the environment. Migrating your usual database leaves columns behind that break game creation on other branches.

## 2. Set up the board

`POST /api/test/login/` with `{"username": "..."}` logs in as that user, creating it if needed, without Google sign-in.

Use the lightest way to reach the state:

- **A preset.** Each file in `backend/rorapp/data/presets/` describes a board (phase, factions, senators, wars, fleets), and `"extends"` builds on another preset. Create a game with three factions, then `POST /api/test/load-preset/<game_id>/` with `{"preset": "<name>"}`. `setupGame` in `frontend/tests/helpers/game.ts` does all of this. Add a preset if the state is likely to be needed again.
- **A throwaway script**, when a preset can't express the state (for example a motion on the floor with some votes already cast). Build the board the way the backend tests do, call real engine functions such as `submit_action` and `tick` so the log shows genuine lines, and finish with `send_game_state(game.id)`. Run it with `python manage.py shell -c "exec(open(r'<path>').read())"`, because piping a file into `manage.py shell` breaks on multi-line statements. Don't commit it.

To fix a random outcome, queue it before the click that triggers it: `POST /api/test/resolver/<game_id>/dice/` with `{"values": [7]}`. The other queues (mortality chits, casualties, veterans) are in `backend/rorapp/views/dev_resolver.py`, and the Debug Tools panel does the same by hand.

## 3. Capture

Playwright is installed in `frontend/node_modules`. A script outside `frontend/` can load it with `createRequire("<repo>/frontend/package.json")`.

```js
const page = await browser.newPage({ viewport: { width: 1500, height: 950 } })
await page.goto(FRONTEND)
await page.evaluate(
  ([backend, username]) =>
    fetch(`${backend}/api/test/login/`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username }),
    }),
  [BACKEND, "player2"],
)
await page.goto(`${FRONTEND}/games/${gameId}`)
await page.waitForLoadState("networkidle")
await page.getByRole("button", { name: "Veto", exact: true }).click()
await page.evaluate(() =>
  document.querySelectorAll("nextjs-portal").forEach((el) => el.remove()),
)
await page.screenshot({ path: "1234_1.png" })
```

- Log in from inside the page, so the cookie lands in the browser.
- Remove `nextjs-portal` before every shot. It is the Next.js dev badge.
- Take one shot per step, from the view of the player the step is about. Another player's view is often worth a shot too, for example to show what they are not offered.

## 4. Post

`gh` can't upload images. Either drag them into the comment box in a browser, or commit them to a branch of your fork (such as `pr-screenshots`) and link `https://raw.githubusercontent.com/<owner>/<fork>/<branch>/<file>`.

Post a PR comment rather than editing the body. Open with one sentence on what the board was set up to show, then put the images in a collapsed block with a caption each:

```md
Browser test on a set-up board: Faction 2 holds a Tribune while a Censor election is being voted on.

<details>
<summary>Screenshots</summary>

**Faction 2 is offered a veto**

![](https://raw.githubusercontent.com/...)

</details>
```

## 5. Clean up

Stop the servers you started, and check their ports are free afterwards, because a `next dev` child process can outlive its terminal. Delete the untracked `frontend/AGENTS.md` that `next dev` may write, and drop any database you made for the branch.
