import os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
os.environ['PULSECLICK_PROFILE_PATH']=str(ROOT/'build'/'debug-profile.json')
import customtkinter as ctk
from PIL import ImageGrab,ImageTk
from pulseclick.ui import PulseClickApp
ctk.set_window_scaling(1.0);ctk.set_widget_scaling(1.0)
app=PulseClickApp()
def pump():
 for _ in range(30):app.update();time.sleep(.01)
def shot(name):
 app.update();x,y=app.winfo_rootx(),app.winfo_rooty();ImageGrab.grab(bbox=(x,y,x+app.winfo_width(),y+app.winfo_height()),all_screens=True).save(ROOT/'build'/name)
try:
 app.geometry('1200x820+40+20');pump()
 app.settings.window_image_path=str(ROOT/'build'/'window-layer-test.png');app._apply_window_background();app._window_opacity_changed(0);pump()
 scroll=app.current_action_label.master;surface=scroll._pulseclick_surface_label
 print('geometry',scroll.winfo_rootx()-app.winfo_rootx(),scroll.winfo_rooty()-app.winfo_rooty(),scroll.winfo_width(),scroll.winfo_height())
 print('surface',surface.winfo_width(),surface.winfo_height(),'children',[(str(c),c.winfo_manager()) for c in scroll.winfo_children()])
 rec=app._surface_compositor._records[id(scroll)];im=ImageTk.getimage(rec[2]);print('photo',im.getpixel((200,200)))
 shot('debug-profile-normal.png')
 surface.tk.call('raise',surface._w);pump();shot('debug-profile-raised.png')
finally:app._on_close()
