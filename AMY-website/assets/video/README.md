# Website videos

| File | Where it shows |
|---|---|
| `hero.mp4` (+ optional `hero.webm`) | Muted, looping hero background. 8–15 s, 1920×1080, no audio, under ~6 MB. |
| `demo.mp4` | Product demo player in the Showcase section (hidden until the file exists). |

Compress with ffmpeg, e.g.:

    ffmpeg -i input.mov -an -vcodec libx264 -crf 28 -preset slow -vf scale=1920:-2 -movflags +faststart hero.mp4
