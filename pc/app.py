import json, os, threading, urllib.request, uuid, webbrowser
from tkinter import filedialog
import customtkinter as ctk
from PIL import Image
import config
from convert import convert, HERE

BG, PANEL, FIELD, RED, RED_HOVER, MUTED = "#100b0d", "#1a1215", "#261b1f", "#ed1424", "#b90f1c", "#a8979c"
STORE = os.path.join(os.path.expanduser("~"), ".kinzwtool.json")
DEVICE = f"{uuid.getnode():012x}"
ALLOW_SKIP = True  # للتجربة فقط: خله False قبل ما تبيع البرنامج

def asset(name): return os.path.join(HERE, "assets", name)
def image(name, size): return ctk.CTkImage(Image.open(asset(name)), size=(size, size))
def font(size, bold=False): return ctk.CTkFont("Segoe UI", size, "bold" if bold else "normal")

def check(key):
    req = urllib.request.Request(config.SERVER_URL + "/api/check", json.dumps({"key": key, "device": DEVICE}).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "KinzwTool"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.load(r)
    except Exception:
        raise RuntimeError("ما قدرت أتصل بالسيرفر. تأكد من الإنترنت")
    if res.get("ok") is not True:
        raise RuntimeError(res.get("error", "المفتاح غير صالح"))
    return res["until"]

ctk.set_appearance_mode("dark")
root = ctk.CTk(fg_color=BG)
root.title("KinzwTool"); root.geometry("820x520"); root.resizable(False, False)
# customtkinter يضع أيقونته بعد التشغيل، فنحط أيقونتنا بعدها
root.after(300, lambda: root.iconbitmap(asset("icon.ico")))

def label(parent, text, size=14, color="white", bold=False):
    return ctk.CTkLabel(parent, text=text, font=font(size, bold), text_color=color, wraplength=440)

def button(parent, text, cmd, primary=True, **kw):
    style = dict(fg_color=RED, hover_color=RED_HOVER) if primary else dict(fg_color=FIELD, hover_color="#362429")
    return ctk.CTkButton(parent, text=text, command=cmd, height=46, corner_radius=12, font=font(15, True), **style, **kw)

side = ctk.CTkFrame(root, width=260, fg_color=PANEL, corner_radius=0)
side.pack(side="right", fill="y"); side.pack_propagate(False)
ctk.CTkLabel(side, text="", image=image("icon.png", 96)).pack(pady=(56, 14))
label(side, "KinzwTool", 28, bold=True).pack()
label(side, "تجهيز الفيديو للتيك توك", 14, MUTED).pack()
for name, user, url in (("insta.png", config.INSTAGRAM, "https://instagram.com/"), ("tiktok.png", config.TIKTOK, "https://www.tiktok.com/@")):
    button(side, "  @" + user, lambda u=url + user: webbrowser.open(u), False,
           image=image(name, 22)).pack(side="bottom", fill="x", padx=24, pady=(0, 14))

# شاشة التفعيل
login = ctk.CTkFrame(root, fg_color=BG)
label(login, "فعّل اشتراكك", 26, bold=True).pack(pady=(110, 4))
label(login, "الصق المفتاح اللي وصلك من البوت", 14, MUTED).pack(pady=(0, 20))
entry = ctk.CTkEntry(login, width=360, height=48, corner_radius=12, justify="center", font=font(15),
                     fg_color=FIELD, border_width=0, placeholder_text="KZ-XXXX-XXXX-XXXX-XXXX")
entry.pack()
activate_btn = button(login, "تفعيل", lambda: activate(), width=360); activate_btn.pack(pady=12)
button(login, "اشترك من تيليجرام", lambda: webbrowser.open("https://t.me/" + config.BOT), False, width=360).pack()
login_status = label(login, "", 13, MUTED); login_status.pack(pady=14)
if ALLOW_SKIP:
    button(login, "تخطي (للتجربة)", lambda: skip(), False, width=360).pack()

# الشاشة الرئيسية (ما تظهر إلا بعد قبول المفتاح)
home = ctk.CTkFrame(root, fg_color=BG)
until_label = label(home, "", 13, MUTED); until_label.pack(pady=(28, 16))
pick_btn = ctk.CTkButton(home, text="اختر الفيديو وابدأ", width=440, height=170, corner_radius=20, font=font(22, True),
                         fg_color=PANEL, hover_color=FIELD, border_width=2, border_color=RED, command=lambda: pick())
pick_btn.pack()
label(home, "عدد الإطارات", 13, MUTED).pack(pady=(22, 6))
fps = ctk.CTkSegmentedButton(home, values=["الأصلي", "30", "60", "120"], width=440, height=36, font=font(14),
                             fg_color=FIELD, unselected_color=FIELD, selected_color=RED, selected_hover_color=RED_HOVER)
fps.set("الأصلي"); fps.pack()
hdr = ctk.CTkSwitch(home, text="احتفظ بـ HDR", font=font(14), progress_color=RED); hdr.select(); hdr.pack(pady=18)
bar = ctk.CTkProgressBar(home, width=440, height=6, mode="indeterminate", progress_color=RED, fg_color=FIELD)
status = label(home, "جاهز", 14, MUTED); status.pack(side="bottom", pady=22)

license_key = ""

def ui(fn, *a, **kw): root.after(0, lambda: fn(*a, **kw))

def show_login(message=""):
    home.pack_forget(); login.pack(side="left", fill="both", expand=True)
    activate_btn.configure(state="normal"); login_status.configure(text=message)

def show_home(key, until):
    global license_key
    license_key = key
    with open(STORE, "w") as f: json.dump({"key": key}, f)
    login.pack_forget(); home.pack(side="left", fill="both", expand=True)
    until_label.configure(text=f"اشتراكك: {until}")

def skip():
    global license_key
    license_key = None
    login.pack_forget(); home.pack(side="left", fill="both", expand=True)
    until_label.configure(text="وضع التجربة بدون اشتراك")

def activate():
    key = entry.get().strip().upper()
    if not key: return login_status.configure(text="اكتب المفتاح أولاً")
    activate_btn.configure(state="disabled"); login_status.configure(text="جاري التحقق...")
    def job():
        try:
            until = check(key)
        except Exception as e:
            return ui(show_login, str(e))
        ui(show_home, key, until)
    threading.Thread(target=job, daemon=True).start()

def finish(message):
    bar.stop(); bar.pack_forget()
    pick_btn.configure(state="normal"); status.configure(text=message)

def work(src, dst, rate, keep):
    if license_key is not None:
        try:
            check(license_key)
        except Exception as e:
            ui(finish, "جاهز"); return ui(show_login, str(e))
    ui(status.configure, text="جاري المعالجة... خل البرنامج مفتوح")
    try:
        message = f"تم وانحفظ الفيديو ({convert(src, dst, rate, keep)})"
    except Exception as e:
        message = f"فشلت المعالجة: {e}"
    ui(finish, message)

def pick():
    src = filedialog.askopenfilename(filetypes=[("Video", "*.mp4 *.mov *.mkv *.webm *.avi")])
    if not src: return
    dst = filedialog.asksaveasfilename(defaultextension=".mp4", initialfile="KinzwTool_ready.mp4", filetypes=[("MP4", "*.mp4")])
    if not dst: return
    if os.path.abspath(dst) == os.path.abspath(src): return status.configure(text="اختر اسم غير اسم الملف الأصلي")
    pick_btn.configure(state="disabled"); bar.pack(); bar.start()
    status.configure(text="جاري التحقق من الاشتراك...")
    rate = int(fps.get()) if fps.get().isdigit() else 0
    threading.Thread(target=work, args=(src, dst, rate, bool(hdr.get())), daemon=True).start()

def start():
    try:
        with open(STORE) as f: key = json.load(f)["key"]
    except Exception:
        return show_login()
    entry.insert(0, key)
    show_home(key, "جاري التحقق...")  # يدخل على طول ويتحقق بالخلفية
    def job():
        try:
            until = check(key)
        except Exception as e:
            return ui(show_login, str(e))
        ui(until_label.configure, text=f"اشتراكك: {until}")
    threading.Thread(target=job, daemon=True).start()

start()
root.mainloop()
