import json, os, shutil, subprocess, sys, tempfile
from patcher import patch

HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def tool(name):
    local = os.path.join(HERE, name + ".exe")
    return local if os.path.exists(local) else shutil.which(name) or name

def run(args):
    p = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", creationflags=FLAGS)
    if p.returncode: raise RuntimeError(p.stderr.strip()[-300:])
    return p.stdout

def convert(src, dst, fps=0, keep_hdr=True):
    info = json.loads(run([tool("ffprobe"), "-v", "error", "-show_streams", "-of", "json", src]))["streams"]
    video = next(s for s in info if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info)
    source_hdr = video.get("color_transfer") in ("arib-std-b67", "smpte2084")
    hdr = keep_hdr and source_hdr
    vf = ["scale='if(gt(min(iw,ih),1080),if(lt(iw,ih),1080,-2),trunc(iw/2)*2)':'if(gt(min(iw,ih),1080),if(lt(iw,ih),-2,1080),trunc(ih/2)*2)'"]
    if fps: vf.append(f"fps={fps}")
    if source_hdr and not hdr:
        vf.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable,zscale=t=bt709:m=bt709:r=tv")
    elif hdr:
        vf.append("zscale=t=arib-std-b67:p=bt2020:m=bt2020nc:r=tv")
    vf.append("format=" + ("yuv420p10le" if hdr else "yuv420p"))
    codec = ["libx265", "-tag:v", "hvc1"] if hdr else ["libx264", "-profile:v", "main"]
    color = ("bt2020", "arib-std-b67", "bt2020nc") if hdr else ("bt709",) * 3
    args = [tool("ffmpeg"), "-y", "-v", "error", "-i", src]
    if not has_audio: args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest"]
    args += ["-map", "0:v:0", "-map", "0:a:0" if has_audio else "1:a:0", "-map_metadata", "-1", "-map_chapters", "-1",
             "-vf", ",".join(vf), "-c:v", *codec, "-b:v", "18M", "-maxrate", "20M", "-bufsize", "36M",
             "-color_primaries", color[0], "-color_trc", color[1], "-colorspace", color[2],
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    with tempfile.TemporaryDirectory() as tmp:
        mid = os.path.join(tmp, "encoded.mp4")
        run(args + [mid])
        patch(mid, dst)
    return "HDR" if hdr else "SDR"
