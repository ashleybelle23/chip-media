# Content Desk → Buffer sync

The procedure Claude runs on every sync (the hourly scheduled task, or when Ashley asks to "sync to Buffer").

- **Content Desk** artifact: slug `b17502ff-4f1a-42bc-87a3-414e7f83a583`. Use the `claude-artifacts` db tools.
- **Buffer**: organization `6b0e10c302ceee039e66d64d` ("My organization", annesexton28@gmail.com).
- Channel IDs per network are on the brand document, in `buffer.channels`.

## Rules
- Only send posts that are approved in Content Desk (`status == "approved"`). Approval comes from Ashley, or from her client on the client review page (step 0 copies the client's recorded decision; that is the client approving, not you). Never approve, edit or rewrite anything on your own judgment.
- Use `schedulingType: "automatic"`, and never `shareNow`.
- Buffer's free plan holds 10 scheduled posts per channel. If a channel already has 10, stop for that channel and leave the rest for the next sync.
- If anything fails, write the reason to the post's `bufferError` field and move on. Don't retry in a loop.

## Step 0: Client review (run this first, every sync)
Some brands have a client review page: the brand document has `client.slug` (ABCF: `09617161-ccc4-402d-a383-22b67c5a443f`). It is a separate artifact with its own database, read and written with the same `claude-artifacts` db tools. Ashley sends drafts to it from Content Desk; the client approves them or asks for changes there. For each brand with `client.slug`:
1. **Withdraw.** For desk posts of that brand whose `review.status` is `"recalled"`, or whose `status` is `"denied"` while `review.status` is `"pending"`: if `items/<post id>` exists on the review page, `db_write update` it with `state: "withdrawn"`.
2. **Send new or revised posts.** `db_query posts` where `brandId` is the brand and `review.status == "pending"`. For each, read `items/<post id>` on the review page. If it is missing, or its `round` differs from the post's `review.round`, or its `state` is `"withdrawn"`:
   - Copy the visuals with `copy_asset` (from the desk slug to the review slug, ids = the post's `imageIds`, plus `videoId` if set). Use the returned `/_blob/...` urls.
   - `db_write set` `items/<post id>` = `{postId, platform, account: <post.identityName, or the brand name + " (official)">, when: <post.when or "">, text: <post.text>, format, media: [{type: "image" | "video", url, alt: <first 80 chars of the visual brief>}], round: <review.round>, lastFeedback: <review.lastFeedback or "">, sentAt: <review.sentAt>, state: null}`. A post with no visual yet still goes, with `media: []`.
3. **Bring decisions back.** `db_list decisions` on the review page. Skip a decision unless its `round` equals the item's `round` and the desk post still has `review.status == "pending"` with the same `review.round`. Look up the name of `by` with `db_profiles` on the review page (fall back to "the client").
   - `status == "approved"`: on the desk post, `db_write update` with `review` = the existing review plus `{status: "approved", decidedAt: <decision at>, by: <name>, feedback: <decision feedback>}`, and, only if the post's `status` is still `"draft"`, `status: "approved"`. Then update the item with `state: "approved"`. The post is then picked up by the Buffer steps below in this same run.
   - `status == "changes"`: on the desk post, set `review` = the existing review plus `{status: "changes", decidedAt, by: <name>, feedback: <decision feedback>}`. Leave the text and status alone. Update the item with `state: "changes", feedback: <decision feedback>`.
4. Never edit a post's text, visuals or time because of client feedback; Ashley does that. Never write to `decisions` on the review page.
5. Include in the final summary line how many posts went to the client and how many decisions came back.

## Steps
1. `git clone --depth 1 https://github.com/ashleybelle23/chip-media`, then `pip install playwright` if it's missing. Chrome is at `/usr/bin/google-chrome`.
2. Read the brands with `db_list brands`. A brand takes part if it has `buffer.channels`.
3. Find posts to send with `db_query posts` where `status == "approved"`. Keep posts that:
   - have no `buffer.id` yet
   - have **no `remix` field** (remixes can't go through Buffer; see "Remix emails" below)
   - have a Buffer channel for their account and network: if the post has an `identity`, use `brand.identities[id == identity].channels[platform]`; otherwise `brand.buffer.channels[platform]`. If there's none, set `bufferError: "<account name>'s <network> isn't connected to Buffer yet."` once and skip it.
   - have a `format` other than `text` (Instagram needs media)
   - have a `when` that is empty or in the future, **or** have `asap: true` (Ashley tapped Post ASAP; send these first, whatever `when` says)

   If a post has no `spec`, set `bufferError: "No visual yet. Click Make visual in Content Desk."` and skip it.
4. For each post:
   1. Write a job file: `{"postId": <id>, "format": <format>, "spec": <spec>, "brand": <contents of renderer/brand-<brandId>.json>}`.
   2. Run `python3 renderer/render.py job.json media/<brandId>`.
   3. `git add` the files, commit, and push to `main`. Note the commit SHA.
   4. The media URLs are `https://cdn.jsdelivr.net/gh/ashleybelle23/chip-media@<SHA>/<path>`.
5. Create the Buffer post with `create_post`:
   - `channelId`: the channel found above (the post's account, or the brand's official channel).
   - `text`: the post's `text`.
   - `schedulingType`: `"automatic"`.
   - Instagram: `metadata.instagram = {type: "reel" for format reel, else "post"; shouldShareToFeed: true; isAiGenerated: true}`.
   - TikTok: `metadata.tiktok = {isAiGenerated: true}`.
   - YouTube (Buffer service `youtube`): needs the video (format reel). `metadata.youtube = {type: "short", title: <first line of text, max 100 characters>, categoryId: "29" for brand abcf (Nonprofits & Activism), "23" for chip (Comedy), otherwise "22", privacy: "public", madeForKids: false, isAiGenerated: true}`. `text` is the rest of the post after the first line (the description). If the post has no video, set `bufferError: "YouTube needs a video. Click Make visual in Content Desk."` and skip.
   - Facebook (Buffer service `facebook`): `metadata.facebook = {type: "reel" for format reel, else "post"}`. Buffer can't post to personal Facebook profiles; if the account's channel isn't a Page, set `bufferError` saying to post it by hand.
   - X (`buffer.channels.x`, Buffer service `twitter`): `metadata.twitter = {isAiGenerated: true}`; images go in `assets` like Instagram (up to 4). Text must be 280 characters or fewer; if longer, set `bufferError: "Over 280 characters for X. Shorten it in Content Desk."` and skip.
   - `assets`: a `video` for a reel, otherwise one `image` per JPEG, in order, with `altText` taken from the frame titles.
   - Timing: if `asap` is true, use `mode: "customScheduled"` with `dueAt` = now + 5 minutes (America/Denver offset from `get_account`). Still never `shareNow`.
   - Otherwise, if `when` is set, use `mode: "customScheduled"` with `dueAt` = `when` plus the America/Denver offset (from `get_account`). Otherwise use `mode: "addToQueue"`, which is Buffer's next open slot.
6. Write back to the post with `db_write update` (ifVersion from the query):
   - `buffer: {id, status: "scheduled", dueAt, sentToBufferAt: <epoch ms>, media: [urls]}`
   - `scheduledAt: <epoch ms>`
   - remove `bufferError`
7. Refresh earlier sends. For posts whose `buffer.status` is `"scheduled"` and whose `dueAt` has passed, call `get_post`. Once Buffer reports the post as sent, set `buffer.status: "sent"` and `postedAt`. If Buffer reports an error, copy it into `bufferError`.
8. Refresh results (feeds the learning loop). For each brand with `buffer.channels`, for each channel: `list_posts` with `status: ["sent"]`, `includeMetrics: true`, `first: 30`, sorted by `dueAt` desc. For every post that has `metrics`, write `metrics/b_<buffer post id>` with `db_write set`:
   `{brandId, platform: <the channels key, e.g. instagram or x>, postId: <Content Desk post id whose buffer.id matches, else null>, text: <first 600 chars>, when and date: <sentAt as local America/Denver time, YYYY-MM-DDTHH:MM>, format, pillar, hook (from the matching Content Desk post, else format from the asset type and pillar "(not from the desk)"), views, reach, impressions, likes (from reactions), comments, shares, saves, clicks, follows, avgPlaySec (averageTimeWatched), watchSec (totalTimeWatched × 60), source: "Buffer, pulled <date>", importedAt: <epoch ms, only if the doc is new or any number changed; otherwise keep the old importedAt>}`.
   Only include fields Buffer returned. Skip posts with no metrics yet. This keeps Performance current and lets Content Desk re-run its review automatically.
9. Finish with one line: how many posts were sent, how many are waiting, and any errors.

## Sync on request
If Ashley asks in chat to "sync CHIP to Buffer now", run these same steps immediately.

# Remix emails

Instagram only lets people remix inside its app, so approved remix posts are emailed to Ashley instead of going to Buffer. This runs as its own hourly scheduled task, which has the Gmail connector.

## Rules
- Only email posts with `status == "approved"` **and** a `remix` field. Never approve, edit or rewrite anything yourself.
- Send only to **annesexton28@gmail.com**. Never email anyone else.
- One email per post: skip any post that already has `remixEmail.sentAt`.
- If anything fails, write the reason to `remixEmail.error` and move on.

## Steps
1. Clone this repo and install Playwright, as in the Buffer steps.
2. `db_query posts` where `status == "approved"`; keep posts with a `remix` field and no `remixEmail.sentAt`. A post with no `spec` gets `remixEmail.error: "No visual yet. Click Make visual in Content Desk."`.
3. Render CHIP's clip exactly as in Buffer steps 4.1–4.4 (format `reel`), and note the jsDelivr URL.
4. Send the email with the Gmail connector's send tool, to annesexton28@gmail.com:
   - Subject: `CHIP remix ready: TKT-<num, 5 digits> (<remix.creator or "Reel">)`
   - Body (plain text):
     ```
     CHIP's clip (tap to open, then save it to your phone):
     <clip URL>

     The original Reel: <remix.url>

     Caption (copy this):
     <post text>

     How to post it:
     1. Open the original Reel in Instagram.
     2. Tap ••• then Remix, and choose: <layout, in words>.
     3. Add CHIP's clip from your gallery.
     4. Paste the caption and share.
     ```
     Layouts in words: sequential = "Add to sequence (CHIP after the clip)", side = "Side by side", react = "React (CHIP in the corner)", greenscreen = "Green screen (clip behind CHIP)".
   - If the connector can only create drafts, create the draft addressed to annesexton28@gmail.com instead and note `draft: true`.
5. Write back with `db_write update`: `remixEmail: {sentAt: <epoch ms>, to: "annesexton28@gmail.com", clip: <URL>, draft: <true if only a draft>}`, and remove `remixEmail.error`.
6. Finish with one line: how many remix emails were sent, and any errors. If there was nothing to do, say so in one line.
