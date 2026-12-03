# AI art sync

Not active yet: run this only when a scheduled task or Ashley explicitly asks for the AI art sync.

Content Desk (artifact slug `b17502ff-4f1a-42bc-87a3-414e7f83a583`) asks for AI background art only when Ashley clicks **Make AI art** on a post. Each brand with `aiArt.enabled` has its own media repo in `aiArt.repo` (ABCF: `ashleybelle23/abcf-media`). That repo holds the brand's `OPENAI_API_KEY` as an Actions secret and a GitHub Action that turns `jobs/<key>.json` into `art/<key>.png` and writes `jobs/<key>.result.json`.

## Steps (each run)
1. For each brand with `aiArt.enabled` and `aiArt.repo`: attach the repo with add_repo (access "push") and clone it with `--depth 1`.
2. **Send new requests.** `db_query posts` where `brandId` is the brand and `aiArt.status == "requested"`. At most 10 per run. For each, key = `<post id>-r<aiArt.round>`. If `jobs/<key>.json` doesn't exist, write `{"postId": <post id>, "prompt": <aiArt.prompt>, "size": <aiArt.size or "1024x1536">, "quality": <aiArt.quality or "medium">, "exact": true}` there, plus `"text": <aiArt.headline>` when `aiArt.mode == "full"` (the image model letters that exact headline into the design). Commit all new jobs in one commit and push. Then `db_write update` each post: `aiArt` = existing plus `{status: "generating", jobKey: <key>, sentAt: <now>}`.
3. **Collect finished art.** For posts with `aiArt.status == "generating"`: `git pull`, then read `jobs/<jobKey>.result.json`.
   - `status == "ready"`: convert `art/<jobKey>.png` to a JPEG (longest side 1600 px, quality 88), copy it under /home/claude, `upload_asset` it to the Content Desk, and update the post's `aiArt` = existing plus `{status: "ready", assetId: <opaque_id>, applied: false}`. The Content Desk re-renders the visual with it the next time it's open.
   - `status == "failed"`: update `aiArt` = existing plus `{status: "failed", error: <error>}`.
   - No result yet after 30 minutes: leave it for the next run.
4. Never create a job for a post that isn't `"requested"`, never resend a job key that already has a result, and never edit a post's text, spec or status.
5. Add to the final summary line how many AI art requests were sent and how many came back.
