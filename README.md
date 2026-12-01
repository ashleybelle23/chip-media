# chip-media

This repo holds the public media for posts that were **approved** in Content Desk. Buffer fetches each image or video from here, then publishes it to Instagram.

- `media/<brand>/`: rendered post media (JPEG images, MP4 Reels), served through jsDelivr.
- `renderer/`: the same canvas renderer Content Desk uses, run headless (`render.py`).
- `art/`: brand art libraries the renderer draws from.
- `fonts/`: openly licensed fonts (licenses included).
- `SYNC.md`: the Content Desk → Buffer sync procedure.

Everything here is public, which is intentional: these files are going to be posted publicly. Don't put anything private in this repo.
