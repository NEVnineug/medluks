"""Build optimized images and videos from the original site's downloaded media.

Usage: python3 tools/prepare_assets.py <downloaded_root> src/static
<downloaded_root> mirrors the original URL paths (/static/assets/img/..., /media/...).
Outputs src/static/img/<path>.webp plus -480/-960 width variants where useful.
"""
import os, sys, subprocess
from PIL import Image

SRC, DST = sys.argv[1], sys.argv[2]
done = 0
def out_path(rel):
    rel = rel.replace('static/assets/img/', '').replace('media/', '')
    base, _ = os.path.splitext(rel)
    return os.path.join(DST, 'img', base)

for root, _, files in os.walk(SRC):
    for f in files:
        p = os.path.join(root, f)
        rel = os.path.relpath(p, SRC)
        ext = f.lower().rsplit('.', 1)[-1]
        if ext not in ('webp', 'jpg', 'jpeg', 'png'):
            continue
        o = out_path(rel)
        os.makedirs(os.path.dirname(o), exist_ok=True)
        im = Image.open(p)
        im = im.convert('RGBA' if im.mode in ('RGBA', 'LA', 'P') else 'RGB')
        w, h = im.size
        if w > 1920:
            im = im.resize((1920, round(h * 1920 / w)), Image.LANCZOS); w, h = im.size
        if ext in ('jpg', 'jpeg') and w > 900:
            # founder portraits come as large JPEGs: crop square, 900px
            s = min(w, h); im = im.crop(((w - s) // 2, 0, (w - s) // 2 + s, s)).resize((900, 900), Image.LANCZOS); w, h = im.size
        im.save(o + '.webp', 'WEBP', quality=80, method=6)
        for vw in (480, 960):
            if w > vw * 1.25:
                im.resize((vw, round(h * vw / w)), Image.LANCZOS).save(o + '-%d.webp' % vw, 'WEBP', quality=78, method=6)
        done += 1
print('images', done)

# videos: 720p H.264, no audio, faststart; plus a sharp poster frame
vids = {'index/hero_bg_video': 2, 'medpractice/about/hero_bg_medpractice': 1, 'dentistry/about/hero_bg_dentistry': 1}
for v, t in vids.items():
    src = os.path.join(SRC, 'static/assets/img', v + '.mp4')
    o = os.path.join(DST, 'video', os.path.basename(v))
    os.makedirs(os.path.dirname(o), exist_ok=True)
    if not os.path.exists(o + '.mp4'):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-an', '-vf', 'scale=1280:-2,fps=25', '-c:v', 'libx264',
                        '-preset', 'slow', '-crf', '28', '-profile:v', 'main', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', o + '.mp4'], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', src, '-frames:v', '1', '-vf', 'scale=1280:-2', o + '-poster.png'], check=True)
    Image.open(o + '-poster.png').convert('RGB').save(o + '-poster.webp', 'WEBP', quality=72, method=6)
    os.remove(o + '-poster.png')
    print(v, os.path.getsize(o + '.mp4') // 1024, 'KB')
