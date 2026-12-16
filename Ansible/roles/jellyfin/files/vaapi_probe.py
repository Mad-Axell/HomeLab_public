#!/usr/bin/python3
"""Verify hardware video decode, scaling and encode as the service user."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile


DEVICE = sys.argv[1]
FFMPEG = "/usr/lib/jellyfin-ffmpeg/ffmpeg"
FFPROBE = "/usr/lib/jellyfin-ffmpeg/ffprobe"


def encode(*arguments):
    subprocess.run([FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error", *arguments],
                   check=True, timeout=30)


with tempfile.TemporaryDirectory(prefix="jellyfin-vaapi-") as directory:
    source = str(Path(directory) / "source.mp4")
    output = str(Path(directory) / "transcoded.mp4")
    encode("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=24:duration=2",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", source)
    encode("-hwaccel", "vaapi", "-hwaccel_device", DEVICE, "-hwaccel_output_format", "vaapi",
           "-i", source, "-vf", "scale_vaapi=w=640:h=360", "-c:v", "h264_vaapi", "-an", output)
    result = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-count_frames",
         "-show_entries", "stream=codec_name,width,height,nb_read_frames", "-of", "json", output],
        capture_output=True, check=True, text=True, timeout=10,
    )
    expected = {"codec_name": "h264", "width": 640, "height": 360, "nb_read_frames": "48"}
    if json.loads(result.stdout)["streams"] != [expected]:
        raise SystemExit("The hardware transcoder did not return the expected H.264 frames")
    print("VA-API decode, scale and H.264 encode verified on 48 frames")
