# Client review sync

Not active yet: run this only when a scheduled task or Ashley explicitly asks for the client review sync.

## Steps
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

