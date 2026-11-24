import os, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
os.environ['PULSECLICK_PROFILE_PATH']=str(ROOT/'build'/'inspect-profile.json')
import customtkinter as ctk
from pulseclick.ui import PulseClickApp
from pulseclick.surfaces import SurfaceLabel
ctk.set_window_scaling(1.0); ctk.set_widget_scaling(1.0)
app=PulseClickApp()
try:
    app.geometry('1200x820+40+20')
    for _ in range(30): app.update(); time.sleep(.01)
    from PIL import Image
    photo=ROOT/'build'/'window-layer-test.png'
    app.settings.window_image_path=str(photo)
    app._apply_window_background(); app._window_opacity_changed(0)
    for _ in range(20): app.update(); time.sleep(.01)
    app._refresh_background_surfaces(); app.update()
    for widget in [app.summary_label,app.current_action_label,app.window_opacity_value,app.status_label]:
        print(repr(widget.cget('text')), 'anchor',widget._anchor,'id',widget._surface_text_id,'type',widget._canvas.type(widget._surface_text_id),'tags',widget._canvas.gettags(widget._surface_text_id),'widget',widget.winfo_width(),widget.winfo_reqwidth(),'canvas',widget._canvas.winfo_width(),widget._canvas.cget('width'),'labelreq',widget._label.winfo_reqwidth(),'coords',widget._canvas.coords(widget._surface_text_id),'manager',widget._label.winfo_manager())
    scroll=app.current_action_label.master
    print('scroll',scroll.winfo_width(),scroll.winfo_height(),'bg',tk_rgb := scroll.cget('fg_color'),'surface',hasattr(scroll,'_pulseclick_surface_label'))
    label=scroll._pulseclick_surface_label
    print('plain',label.winfo_width(),label.winfo_height(),label.cget('image'),label.cget('bg'))
    rec=app._surface_compositor._records[id(scroll)]
    from PIL import ImageTk
    image=ImageTk.getimage(rec[2])
    print('photo',image.size,'pixels',image.getpixel((10,10)),image.getpixel((image.width//2,image.height//2)),'place',label.place_info())
    image.save(ROOT/'build'/'inspect-scroll.png')
finally:
    app._on_close()
