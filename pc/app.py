import json, os, threading, urllib.request, uuid, webbrowser
import tkinter as tk
from tkinter import filedialog
import config
from convert import convert, HERE

BG, RED, CARD = "#0d0003", "#ed1424", "#1c0509"
STORE = os.path.join(os.path.expanduser("~"), ".kinzwtool.json")
DEVICE = f"{uuid.getnode():012x}"

def check(key):
    req = urllib.request.Request(config.SERVER_URL + "/api/check", json.dumps({"key": key, "device": DEVICE}).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "KinzwTool"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)

root = tk.Tk()
root.title("KinzwTool"); root.geometry("440x600"); root.configure(bg=BG)

def label(text, size=11, **kw):
    w = tk.Label(root, text=text, bg=BG, fg="white", font=("Segoe UI", size), wraplength=400, **kw); w.pack(pady=6); return w

def button(parent, text, cmd, color=RED, **kw):
    return tk.Button(parent, text=text, command=cmd, bg=color, fg="white", activebackground=CARD,
                     activeforeground="white", relief="flat", font=("Segoe UI", 11, "bold"), padx=18, pady=8, **kw)

label("KinzwTool", 28)
try:
    with open(STORE) as f: saved = json.load(f)["key"]
except Exception:
    saved = ""
key = tk.StringVar(value=saved)
label("مفتاح الاشتراك")
tk.Entry(root, textvariable=key, justify="center", width=30, font=("Consolas", 12)).pack(ipady=4)
button(root, "اشترك من تيليجرام", lambda: webbrowser.open("https://t.me/" + config.BOT), CARD).pack(pady=8)

fps, hdr = tk.IntVar(value=0), tk.BooleanVar(value=True)
row = tk.Frame(root, bg=BG); row.pack(pady=8)
opts = dict(bg=BG, fg="white", selectcolor=CARD, activebackground=BG, activeforeground="white")
for v in (0, 30, 60, 120):
    tk.Radiobutton(row, text="same" if not v else str(v), variable=fps, value=v, **opts).pack(side="left", padx=6)
tk.Checkbutton(root, text="احتفظ بـ HDR", variable=hdr, **opts).pack()

def ui(fn, *a): root.after(0, fn, *a)

def work(src, dst, k, rate, keep):
    try:
        try:
            res = check(k)
        except Exception:
            raise RuntimeError("ما قدرت أتصل بالسيرفر")
        if not res.get("ok"): raise RuntimeError(res.get("error", "المفتاح غير صالح"))
        with open(STORE, "w") as f: json.dump({"key": k}, f)
        ui(status.config, {"text": "جاري المعالجة... خل البرنامج مفتوح"})
        kind = convert(src, dst, rate, keep)
        msg = f"تم ({kind}) • الاشتراك: {res['until']}"
    except Exception as e:
        msg = f"فشل: {e}"
    ui(status.config, {"text": msg}); ui(start.config, {"state": "normal"})

def pick():
    k = key.get().strip().upper()
    if not k: return status.config(text="اكتب مفتاح الاشتراك أولاً")
    src = filedialog.askopenfilename(filetypes=[("Video", "*.mp4 *.mov *.mkv *.webm *.avi")])
    if not src: return
    dst = filedialog.asksaveasfilename(defaultextension=".mp4", initialfile="KinzwTool_ready.mp4", filetypes=[("MP4", "*.mp4")])
    if not dst: return
    if os.path.abspath(dst) == os.path.abspath(src): return status.config(text="اختر اسم غير اسم الملف الأصلي")
    start.config(state="disabled"); status.config(text="جاري التحقق...")
    threading.Thread(target=work, args=(src, dst, k, fps.get(), hdr.get()), daemon=True).start()

start = button(root, "اختر الفيديو وابدأ", pick); start.pack(pady=12)
status = label("اختر فيديو")
social = tk.Frame(root, bg=BG); social.pack(side="bottom", pady=18)
icons = []
for name, user, url in (("tiktok", config.TIKTOK, "https://www.tiktok.com/@"), ("insta", config.INSTAGRAM, "https://instagram.com/")):
    icons.append(tk.PhotoImage(file=os.path.join(HERE, "assets", name + ".png")))
    button(social, "  @" + user, lambda u=url + user: webbrowser.open(u), CARD, image=icons[-1], compound="left").pack(side="left", padx=8)
root.mainloop()
