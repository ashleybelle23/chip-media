# Content Desk → Buffer sync

The procedure Claude runs on every sync (the hourly scheduled task, or when Ashley asks to "sync to Buffer").

- **Content Desk** artifact: slug `b17502ff-4f1a-42bc-87a3-414e7f83a583`. Use the `claude-artifacts` db tools.
- **Buffer**: organization `6b0e10c302ceee039e66d64d` ("My organization", annesexton28@gmail.com).
- Channel IDs per network are on the brand document, in `buffer.channels`.

## Rules
- Only send posts that Ashley approved in Content Desk (`status == "approved"`). Never approve, edit or rewrite anything yourself.
- Use `schedulingType: "automatic"`, and never `shareNow`.
- Buffer's free plan holds 10 scheduled posts per channel. If a channel already has 10, stop for that channel and leave the rest for the next sync.
- If anything fails, write the reason to the post's `bufferError` field and move on. Don't retry in a loop.

## Steps
1. `git clone --depth 1 https://github.com/ashleybelle23/chip-media`, then `pip install playwright` if it's missing. Chrome is at `/usr/bin/google-chrome`.
2. Read the brands with `db_list brands`. A brand takes part if it has `buffer.channels`.
3. Find posts to send with `db_query posts` where `status == "approved"`. Keep posts that:
   - have no `buffer.id` yet
   - are on a network in `buffer.channels`
   - have a `format` other than `text` (Instagram needs media)
   - have a `when` that is empty or in the future

   If a post has no `spec`, set `bufferError: "No visual yet. Click Make visual in Content Desk."` and skip it.
4. For each post:
   1. Write a job file: `{"postId": <id>, "format": <format>, "spec": <spec>, "brand": <contents of renderer/brand-<brandId>.json>}`.
   2. Run `python3 renderer/render.py job.json media/<brandId>`.
   3. `git add` the files, commit, and push to `main`. Note the commit SHA.
   4. The media URLs are `https://cdn.jsdelivr.net/gh/ashleybelle23/chip-media@<SHA>/<path>`.
5. Create the Buffer post with `create_post`:
   - `channelId`: from `buffer.channels`.
   - `text`: the post's `text`.
   - `schedulingType`: `"automatic"`.
   - Instagram: `metadata.instagram = {type: "reel" for format reel, else "post"; shouldShareToFeed: true; isAiGenerated: true}`.
   - TikTok: `metadata.tiktok = {isAiGenerated: true}`.
   - `assets`: a `video` for a reel, otherwise one `image` per JPEG, in order, with `altText` taken from the frame titles.
   - Timing: if `when` is set, use `mode: "customScheduled"` with `dueAt` = `when` plus the America/Denver offset (from `get_account`). Otherwise use `mode: "addToQueue"`, which is Buffer's next open slot.
6. Write back to the post with `db_write update` (ifVersion from the query):
   - `buffer: {id, status: "scheduled", dueAt, sentToBufferAt: <epoch ms>, media: [urls]}`
   - `scheduledAt: <epoch ms>`
   - remove `bufferError`
7. Refresh earlier sends. For posts whose `buffer.status` is `"scheduled"` and whose `dueAt` has passed, call `get_post`. Once Buffer reports the post as sent, set `buffer.status: "sent"` and `postedAt`. If Buffer reports an error, copy it into `bufferError`.
8. Finish with one line: how many posts were sent, how many are waiting, and any errors.
