#!/usr/bin/env python3
"""Turn a raw clip into the shop's TikTok format: 1080x1920, 15-30 s, end card.

Text is drawn with Pillow rather than ffmpeg's drawtext, because some ffmpeg
builds lack drawtext and its font paths are awkward to escape on Windows.
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT = HERE / "fonts" / "NotoSansEthiopic.ttf"
WIDTH, HEIGHT, FPS = 1080, 1920, 30
MIN_SECONDS, MAX_SECONDS = 15, 30
HDR_TRANSFERS = {"arib-std-b67", "smpte2084"}  # iPhone/Android HLG, HDR10


class ClipError(Exception):
    """A problem the user can fix; shown without a traceback."""


def parse_time(value):
    """Seconds from '75', '1:15', '0:01:15' or '1:15.5'."""
    try:
        parts = [float(p) for p in value.split(":")]
    except ValueError:
        parts = []
    if not 1 <= len(parts) <= 3 or any(not math.isfinite(p) or p < 0 for p in parts):
        raise argparse.ArgumentTypeError(f"ሰዓቱ ልክ አይደለም: {value} (ምሳሌ: 12 ወይም 1:05)")
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds


def run(command):
    try:
        result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise ClipError(f"{command[0]} አልተገኘም። መጀመሪያ ffmpeg ይጫኑ።")
    if result.returncode:
        raise ClipError(f"{command[0]} አልሰራም:\n{result.stderr.strip()[-1500:]}")
    return result.stdout


def probe(path):
    """Return (video duration, first video stream, has_audio)."""
    info = json.loads(run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                           "-of", "json", str(path)]))
    # Cover art in audio files is reported as a video stream.
    videos = [s for s in info["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")]
    if not videos or "duration" not in info["format"]:
        raise ClipError(f"ፋይሉ ቪዲዮ አይደለም: {path}")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    # The sound can outlast the picture, so prefer the video stream's own length.
    # Some containers, such as MKV, only give the length of the whole file.
    duration = float(videos[0].get("duration") or info["format"]["duration"])
    return duration, videos[0], has_audio


def load_font(size, weight):
    font = ImageFont.truetype(str(FONT), size)
    font.set_variation_by_axes([weight, 100])  # axes: weight, width
    return font


def check_glyphs(text):
    """Refuse characters (such as emoji) that would come out as empty boxes."""
    font = load_font(40, 400)
    missing = bytes(font.getmask("\U0010ffff"))
    bad = sorted({c for c in text if not c.isspace() and bytes(font.getmask(c)) == missing})
    if bad:
        raise ClipError(f"ፎንቱ እነዚህን ምልክቶች አያውቃቸውም: {' '.join(bad)}")


def fit_text(text, size, weight, max_width, max_height):
    """Wrap text on spaces, shrinking it until it fits. Returns (text, font)."""
    while True:
        font = load_font(size, weight)
        lines = []
        for paragraph in text.split("\n"):
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}".strip()
                if line and font.getlength(candidate) > max_width:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        height = len(lines) * sum(font.getmetrics())
        if height <= max_height and max(map(font.getlength, lines)) <= max_width:
            return "\n".join(lines), font
        if size <= 28:
            raise ClipError("ጽሁፉ በጣም ረጅም ነው፤ ያሳጥሩት።")
        size -= 4


def draw_centered(draw, top, text, font, fill):
    """Draw centred lines starting at top; return the y below them."""
    line_height = sum(font.getmetrics())
    for line in text.split("\n"):
        draw.text((WIDTH / 2, top), line, font=font, fill=fill, anchor="ma")
        top += line_height
    return top


def caption_image(text, path):
    """Transparent overlay with the text in a dark box near the top.

    TikTok covers the bottom and the right edge with its own buttons.
    """
    text, font = fit_text(text, 76, 700, 800, 420)
    image = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    lines = text.split("\n")
    top, width = 260, max(map(font.getlength, lines))
    bottom = top + len(lines) * sum(font.getmetrics())
    draw.rounded_rectangle((WIDTH / 2 - width / 2 - 40, top - 24,
                            WIDTH / 2 + width / 2 + 40, bottom + 24), 28, fill=(0, 0, 0, 165))
    draw_centered(draw, top, text, font, "white")
    image.save(path)


def end_card_image(text, path):
    """Dark card: the first line is the large heading, the rest is smaller."""
    heading, _, details = text.partition("\n")
    heading, heading_font = fit_text(heading, 92, 800, 860, 700)
    height = len(heading.split("\n")) * sum(heading_font.getmetrics())
    if details:
        details, details_font = fit_text(details, 60, 500, 860, 600)
        height += 100 + len(details.split("\n")) * sum(details_font.getmetrics())
    image = Image.new("RGB", (WIDTH, HEIGHT), "#14110f")
    draw = ImageDraw.Draw(image)
    y = draw_centered(draw, (HEIGHT - height) / 2, heading, heading_font, "white")
    if details:
        draw.rectangle((WIDTH / 2 - 90, y + 47, WIDTH / 2 + 90, y + 53), fill="#d29a4a")
        draw_centered(draw, y + 100, details, details_font, "#e9e1d8")
    image.save(path)


def shop_text(settings):
    try:
        # utf-8-sig: Windows Notepad may add a byte order mark.
        shop = json.loads(settings.read_text(encoding="utf-8-sig"))
        name, address = shop["name"].strip(), shop["address"].strip()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ClipError(f"{settings} ማንበብ አልተቻለም: {error}")
    if not name or not address:
        raise ClipError(f"የሱቁ ስም ወይም አድራሻ አልተሞላም። {settings} ውስጥ ይሙሉት፣ ወይም --end-card ይጠቀሙ።")
    return f"{name}\n{address}"


def build_filters(video, has_audio, has_caption, fit, clip_seconds, total_seconds):
    chain = []
    if video.get("color_transfer") in HDR_TRANSFERS:
        chain += ["zscale=t=linear:npl=100", "format=gbrpf32le", "zscale=p=bt709",
                  "tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv", "format=yuv420p"]
    chain += ["scale=trunc(iw*sar/2)*2:ih", "setsar=1", f"fps={FPS}"]
    source = f"[0:v:0]{','.join(chain)}"
    cover = f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT}"
    if fit == "crop":
        filters = [f"{source},{cover}[fitted]"]
    else:
        filters = [
            f"{source},split[a][b]",
            f"[a]{cover},gblur=sigma=40,eq=brightness=-0.15[back]",
            f"[b]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease[front]",
            "[back][front]overlay=(W-w)/2:(H-h)/2[fitted]",
        ]
    if has_caption:
        filters.append("[fitted][2:v]overlay=0:0[captioned]")
    last = "captioned" if has_caption else "fitted"
    # Hold the last frame if the picture ends slightly before --end.
    filters += [
        f"[{last}]tpad=stop_mode=clone:stop_duration=2,trim=duration={clip_seconds},"
        "setpts=PTS-STARTPTS,setsar=1,format=yuv420p[main]",
        f"[1:v]fps={FPS},setsar=1,format=yuv420p[card]",
        "[main][card]concat=n=2:v=1:a=0[v]",
    ]
    if has_audio:
        fade = max(clip_seconds - 0.5, 0)
        filters.append(
            f"[0:a:0]atrim=duration={clip_seconds},loudnorm=I=-14:TP=-1.5,"
            f"aresample=48000,aformat=channel_layouts=stereo,afade=t=out:st={fade}:d=0.5,"
            f"apad,atrim=duration={total_seconds}[a_out]")
    else:
        filters.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={total_seconds}[a_out]")
    return ";".join(filters)


def make(args):
    source = args.input
    if not source.is_file():
        raise ClipError(f"ፋይሉ አልተገኘም: {source}")
    output = args.output or source.with_name(f"{source.stem}_tiktok.mp4")
    if output.suffix.lower() != ".mp4":
        raise ClipError("የውጤቱ ፋይል ስም በ .mp4 ማለቅ አለበት።")
    if output.resolve() == source.resolve():
        raise ClipError("ውጤቱ ዋናውን ቪዲዮ መተካት አይችልም፤ ሌላ ስም ይስጡ።")
    if output.exists() and not args.overwrite:
        raise ClipError(f"{output} አስቀድሞ አለ። ለመተካት --overwrite ይጨምሩ።")
    if not output.parent.is_dir():
        raise ClipError(f"ፎልደሩ የለም: {output.parent}")

    clip_seconds = args.end - args.start
    if clip_seconds <= 0:
        raise ClipError("--end ከ --start በኋላ መሆን አለበት።")
    if args.end_seconds < 1:
        raise ClipError("--end-seconds ቢያንስ 1 መሆን አለበት።")
    total_seconds = clip_seconds + args.end_seconds
    if not MIN_SECONDS <= total_seconds <= MAX_SECONDS:
        raise ClipError(
            f"ርዝመቱ {total_seconds:g} ሰከንድ ነው (ቪዲዮ {clip_seconds:g} + መጨረሻ {args.end_seconds:g})። "
            f"ከ {MIN_SECONDS} እስከ {MAX_SECONDS} ሰከንድ መሆን አለበት።")

    # A typed "\n" is a line break, since a terminal can't easily pass a real one.
    card = (args.end_card.replace("\\n", "\n").strip() if args.end_card is not None
            else shop_text(args.shop))
    caption = (args.text or "").replace("\\n", "\n").strip()
    if not card:
        raise ClipError("የመጨረሻው ጽሁፍ ባዶ ነው።")
    check_glyphs(card + caption)

    duration, video, has_audio = probe(source)
    if args.start >= duration or args.end > duration + 0.5:
        raise ClipError(f"ቪዲዮው {duration:.1f} ሰከንድ ብቻ ነው፤ የሰጡት ሰዓት ከዚያ በላይ ነው።")

    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".tiktok-") as folder:
        folder = Path(folder)
        end_card_image(card, folder / "card.png")
        inputs = ["-ss", str(args.start), "-t", str(clip_seconds), "-i", str(source),
                  "-loop", "1", "-framerate", str(FPS), "-t", str(args.end_seconds),
                  "-i", str(folder / "card.png")]
        if caption:
            caption_image(caption, folder / "caption.png")
            inputs += ["-i", str(folder / "caption.png")]
        draft = folder / "out.mp4"
        run(["ffmpeg", "-v", "error", "-nostdin", *inputs, "-filter_complex",
             build_filters(video, has_audio, bool(caption), args.fit, clip_seconds, total_seconds),
             "-map", "[v]", "-map", "[a_out]", "-t", str(total_seconds),
             "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(draft)])

        made_seconds, made, _ = probe(draft)
        size = (made["width"], made["height"])
        if size != (WIDTH, HEIGHT) or abs(made_seconds - total_seconds) > 0.1:
            raise ClipError(f"ውጤቱ ደረጃውን አያሟላም: {size[0]}x{size[1]}, {made_seconds:.1f} ሰከንድ")
        draft.replace(output)
    print(f"ተዘጋጅቷል: {output}\n{size[0]}x{size[1]}, {made_seconds:.1f} ሰከንድ")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles
    parser = argparse.ArgumentParser(description="ጥሬ ቪዲዮን ለ TikTok ያዘጋጃል (1080x1920, 15-30 ሰከንድ)")
    parser.add_argument("input", type=Path, help="ጥሬው ቪዲዮ")
    parser.add_argument("--start", type=parse_time, required=True, help="መጀመሪያ፣ ምሳሌ 0:05")
    parser.add_argument("--end", type=parse_time, required=True, help="መጨረሻ፣ ምሳሌ 0:25")
    parser.add_argument("--text", help="በቪዲዮው ላይ የሚታይ ጽሁፍ")
    parser.add_argument("--end-card", help="የመጨረሻው ጽሁፍ (ካልተሰጠ ከ shop.json)")
    parser.add_argument("--end-seconds", type=float, default=3, help="የመጨረሻው ጽሁፍ ርዝመት (3)")
    parser.add_argument("--fit", choices=("crop", "pad"), default="crop",
                        help="crop: ጎኖቹን ይቆርጣል፤ pad: ሙሉውን ያሳያል")
    parser.add_argument("--shop", type=Path, default=HERE / "shop.json", help="የሱቁ መረጃ ፋይል")
    parser.add_argument("-o", "--output", type=Path, help="የውጤቱ ፋይል")
    parser.add_argument("--overwrite", action="store_true", help="ያለውን ውጤት ይተካል")
    args = parser.parse_args()
    try:
        make(args)
    except ClipError as error:
        sys.exit(f"ስህተት: {error}")


if __name__ == "__main__":
    main()
