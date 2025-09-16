import tkinter as tk
import math, time, threading, random
from PIL import Image, ImageDraw
import pystray
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from comtypes import CLSCTX_ALL
import pygame
pygame.mixer.init()
import os



# -------------------------
# Windows volume via pycaw
# -------------------------
devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume_iface = interface.QueryInterface(IAudioEndpointVolume)

def get_volume():
    return int(volume_iface.GetMasterVolumeLevelScalar() * 100)

def set_volume(v):
    v = max(0, min(100, v))
    # force unmute so Windows doesn’t show the X icon while volume > 0
    volume_iface.SetMute(0, None)
    volume_iface.SetMasterVolumeLevelScalar(v / 100.0, None)
    return v


# -------------------------
# Global state
# -------------------------
state = {
    "running": True,
    "angle": 0.0,
    "angular_vel": 0.0,
    "last_update": time.time(),
    "current_vol": get_volume(),
    "last_crank_time": time.time(),
    "exploded": False,
    "main_root": None,       # Toplevel for main crank
    "main_canvas": None,
    "meter_label": None,
    "spokes": [],
    "handle": None,
    "cx": 110, "cy": 110, "r": 70, "handle_len": 70,
}

# -------------------------
# Decay + rotation thread
# -------------------------
def volume_loop():
    while state["running"]:
        now = time.time()
        dt = now - state["last_update"]
        state["last_update"] = now

        if not state["exploded"]:
            # inertia
            if abs(state["angular_vel"]) > 0.1:
                state["angle"] = (state["angle"] + state["angular_vel"] * dt) % 360
                state["angular_vel"] *= 0.95
                if state["angular_vel"] > 0:
                    state["current_vol"] = min(100, state["current_vol"] + state["angular_vel"] * 0.01)
                    set_volume(state["current_vol"])

            # decay after idle
            if now - state["last_crank_time"] > 0.3:
                if state["current_vol"] > 0:
                    # slow decay
                    new_vol = state["current_vol"] - 4 * dt
                    # keep above floor unless we really reach 0
                    if new_vol <= 1:
                        state["current_vol"] = 0
                        set_volume(0)
                    else:
                        state["current_vol"] = new_vol
                        set_volume(state["current_vol"])

                # wheel slowly spins back even at 0
                state["angle"] = (state["angle"] - 10 * dt) % 360

            # schedule redraw in main thread
            canvas = state.get("main_canvas")
            if canvas:
                canvas.after(0, draw_wheel)

        time.sleep(0.04)

# -------------------------
# Draw wheel (shared)
# -------------------------
def draw_wheel():
    canvas = state.get("main_canvas")
    if not canvas:
        return
    cx, cy, r, handle_len, a = state["cx"], state["cy"], state["r"], state["handle_len"], state["angle"]

    for i, item in enumerate(state["spokes"]):
        ang = i*90 + a
        x1 = cx + r*math.cos(math.radians(ang))
        y1 = cy + r*math.sin(math.radians(ang))
        x2 = cx - r*math.cos(math.radians(ang))
        y2 = cy - r*math.sin(math.radians(ang))
        canvas.coords(item, x1, y1, x2, y2)

    xh = cx + handle_len*math.cos(math.radians(a))
    yh = cy + handle_len*math.sin(math.radians(a))
    canvas.coords(state["handle"], cx, cy, xh, yh)

    if state["meter_label"]:
        state["meter_label"].config(text=f"Volume: {int(state['current_vol'])}%")



#Cranking Loop Sound

crank_channel = None
crank_sound = None

def play_crank_loop():
    global crank_channel, crank_sound
    if crank_sound is None:
        sound_path = os.path.join(os.path.dirname(__file__), "soundfile", "cranking.mp3")
        if os.path.exists(sound_path):
            try:
                crank_sound = pygame.mixer.Sound(sound_path)
            except Exception as e:
                print("Crank sound error:", e)
                return
    # Only play if not already playing
    if crank_channel is None or not crank_channel.get_busy():
        crank_channel = crank_sound.play(loops=-1)

def stop_crank_loop():
    global crank_channel
    if crank_channel is not None:
        crank_channel.stop()
        crank_channel = None



# -------------------------
# Main crank window
# -------------------------
def open_main_crank():
    if state.get("main_root"):
        try:
            state["main_root"].deiconify()
            state["main_root"].lift()
        except:
            pass
        return

    root = tk.Toplevel()
    root.title("Valve Crank Volume")
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    w, h = 240, 290
    x = sw - w - 180   # moved left
    y = sh - h - 140   # moved up
    root.geometry(f"{w}x{h}+{x}+{y}")
    root.resizable(False, False)
    root.attributes("-toolwindow", True)
    state["main_root"] = root

    canvas = tk.Canvas(root, width=220, height=220, bg="black", highlightthickness=0)
    canvas.pack(pady=8)
    meter = tk.Label(root, text=f"Volume: {int(state['current_vol'])}%", font=("Arial", 12))
    meter.pack()

    # draw ring
    cx, cy, r, handle_len = state["cx"], state["cy"], state["r"], state["handle_len"]
    canvas.create_oval(cx-r, cy-r, cx+r, cy+r, outline="white", width=3)

    spokes = [canvas.create_line(0,0,0,0, fill="white", width=2) for _ in range(4)]
    handle = canvas.create_line(0,0,0,0, fill="red", width=4)

    state.update({
        "main_canvas": canvas,
        "meter_label": meter,
        "spokes": spokes,
        "handle": handle,
    })

    def on_drag(event):
        if state["exploded"]:
            return
        cx_, cy_ = state["cx"], state["cy"]
        dx, dy = event.x - cx_, event.y - cy_
        angle = math.degrees(math.atan2(dy, dx))
        prev = state["angle"]
        delta = angle - prev
        if delta < -180: delta += 360
        elif delta > 180: delta -= 360

        if delta > 0:  # clockwise only
            play_crank_loop()
            state["angle"] = (state["angle"] + delta) % 360
            state["angular_vel"] = delta * 5
            state["current_vol"] = min(100, state["current_vol"] + delta * 0.05)
            set_volume(state["current_vol"])
            state["last_crank_time"] = time.time()

            # overcrank check
            if state["current_vol"] >= 100 and delta > 5:
                trigger_explosion()
        else:
            stop_crank_loop()  # stop sound if not spinning clockwise

        draw_wheel()

    canvas.bind("<B1-Motion>", on_drag)

    def on_release(event):
        stop_crank_loop()

    canvas.bind("<ButtonRelease-1>", on_release)

    def refresh():
        if not state["exploded"]:
            meter.config(text=f"Volume: {int(get_volume())}%")
        root.after(150, refresh)

    refresh()

    def on_close():
        try:
            state["main_root"].destroy()
        except:
            pass
        state["main_root"] = None
        state["main_canvas"] = None
        state["meter_label"] = None
        state["spokes"] = []
        state["handle"] = None

    root.protocol("WM_DELETE_WINDOW", on_close)

# -------------------------
# Explosion animation
# -------------------------
def trigger_explosion():
    if state["exploded"]:
        return
    state["exploded"] = True

# play explosion sound
    sound_path = os.path.join(os.path.dirname(__file__), "soundfile", "overcranked.mp3")
    if os.path.exists(sound_path):
        try:
            pygame.mixer.music.load(sound_path)
            pygame.mixer.music.play()
        except Exception as e:
            print("Sound error:", e)


    canvas = state.get("main_canvas")
    if not canvas:
        if state.get("main_root"):
            state["main_root"].after(100, trigger_explosion)
        return

    canvas.delete("all")
    cx, cy = state["cx"], state["cy"]

    steps = 18
    max_r = state["r"] * 2.2
    colors = ["#ff4d4d", "#ff944d", "#ff2b2b", "#ff6f2b"]

    def anim(i=0):
        canvas.delete("anim")
        if i <= steps:
            for j in range(4):
                prog = (i + j*3) / steps
                if prog <= 1.0:
                    rr = 10 + prog * max_r
                    col = colors[j % len(colors)]
                    canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr,
                                       fill=col, outline="", tags="anim")
            canvas.after(40, lambda: anim(i+1))
        else:
            canvas.delete("anim")
            canvas.create_text(cx, cy, text="💥", font=("Arial", 26), fill="yellow", tags="anim")
            state["main_root"].after(500, show_spares_window)

    anim(0)

# -------------------------
# Spares window + drag-ghost
# -------------------------
def show_spares_window():
    sp = tk.Toplevel()
    sp.title("Spare Cranks")
    sp.geometry("300x120+1100+600")
    sp.resizable(False, False)
    sp.attributes("-topmost", True)

    lbl = tk.Label(sp, text="The crank exploded!\nClick to replace.")
    lbl.pack(pady=10)
    btn = tk.Button(sp, text="Replace Crank",
                    command=lambda: (animate_transfer_and_restore(), sp.destroy()))
    btn.pack(pady=10)

# -------------------------
# Transfer animation + restore
# -------------------------
def animate_transfer_and_restore():
    # reset exploded and rebuild main crank fresh with fade-in
    state["exploded"] = False
    if state.get("main_root"):
        try:
            state["main_root"].destroy()
        except:
            pass
        state["main_root"] = None
        state["main_canvas"] = None
        state["meter_label"] = None
        state["spokes"] = []
        state["handle"] = None

    open_main_crank()
    canvas = state.get("main_canvas")

    def replacement_anim(alpha=0):
        if not canvas:
            return
        canvas.delete("fade")
        cx, cy, r = state["cx"], state["cy"], state["r"]
        rr = r * (0.5 + 0.05*alpha)
        canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr,
                           outline="white", width=3, tags="fade")
        if alpha < 10:
            canvas.after(80, replacement_anim, alpha+1)
        else:
            draw_wheel()

    replacement_anim()

# -------------------------
# Tray icon handlers
# -------------------------
def create_icon_image():
    img = Image.new("RGB", (64,64), (0,0,0))
    d = ImageDraw.Draw(img)
    d.rectangle([20,25,30,40], fill=(255,255,255))
    return img

def on_tray_open(icon, item):
    root.after(0, open_main_crank)

def on_tray_exit(icon, item):
    state["running"] = False
    try:
        icon.stop()
    except:
        pass
    try:
        root.quit()
    except:
        pass

# -------------------------
# Main bootstrap
# -------------------------
root = tk.Tk()
root.withdraw()

threading.Thread(target=volume_loop, daemon=True).start()

icon = pystray.Icon("valve_vol", create_icon_image(), menu=pystray.Menu(
    pystray.MenuItem("Open Valve Crank", on_tray_open),
    pystray.MenuItem("Exit", on_tray_exit),
))
threading.Thread(target=icon.run, daemon=True).start()

root.mainloop()
