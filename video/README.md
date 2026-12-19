# LaneSure AI Assist

[Watch the local MP4](out/LaneSure-AI-Assist.mp4) · 32 seconds · 1920 × 1080 · 30 fps · stereo

The Remotion composition uses the LaneSure gallery and brand assets. The opening, phone shots, pointer movements, highlights, and transitions are React animations. The soundtrack is instrumental with no narration. The [LangEase reference](https://www.youtube.com/watch?v=SgmuplXU2iY) inspired the rhythm and camera moves. The video contains no media from that ad.

## Preview and export

From the repository root, install both sets of dependencies once. The web package supplies the same Figtree fonts used in the app.

```sh
npm ci --prefix web
cd video
npm ci
npm run studio
```

To export from `video/`, run `npm run check` and `npm run render`. Remotion may download its browser on the first run. The MP4, generated audio, and staged assets are local build outputs and are ignored by Git.

## Edit the film

| Time | Scene | File |
| --- | --- | --- |
| 0–7 s | Opening question, logo, support home | [Launch.tsx](src/Launch.tsx) |
| 7–10 s | English and Hinglish on mobile | [Launch.tsx](src/Launch.tsx) |
| 10–19 s | Suggested question, reply, and source | [Chat.tsx](src/Chat.tsx) |
| 19–26 s | Sample estimate and itemised calculation | [Finish.tsx](src/Finish.tsx) |
| 26–32 s | Help topics and final logo | [Finish.tsx](src/Finish.tsx) and [Launch.tsx](src/Launch.tsx) |

[The timeline](src/index.tsx) specifies each start frame and duration. [The score](scripts/score.mjs) synthesises the music and effects at 120 BPM, with 15 frames per beat. Update its frame cues if you move a click or transition.

[The asset script](scripts/assets.mjs) copies only the required local files into `public/`. If you replace a screenshot, keep its original dimensions or update the crops and cursor targets. The desktop and mobile screenshots come from the [gallery](../screenshots/README.md). The source close-up typesets the first sentence of clause F1 from page 2 of the v5 private car wording. The payout uses the [saved calculation](../screenshots/archive/02-estimate-evidence.png) for synthetic claim CL-26-0004802 under v4. Its ₹35,970 estimate is subject to approval.
