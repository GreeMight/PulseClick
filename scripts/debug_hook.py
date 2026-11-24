import time
from pulseclick.native import GlobalHotkeyHook, InputController, INPUT, INPUTUNION, KEYBDINPUT, KEYEVENTF_KEYUP, VK_F8

def external(code, flags=0):
    item = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, flags, 0, 0)))
    InputController._send([item])

hook = GlobalHotkeyHook(lambda key: (print('COMMAND', key, flush=True), True)[1])
hook.start()
try:
    print('initial', hook._physical_keys, hook._handled_keys)
    external(VK_F8)
    time.sleep(.2)
    print('after down', hook._physical_keys, hook._handled_keys)
    external(VK_F8, KEYEVENTF_KEYUP)
    time.sleep(.2)
    print('after up', hook._physical_keys, hook._handled_keys)
    external(VK_F8)
    time.sleep(.2)
    print('second down', hook._physical_keys, hook._handled_keys)
    external(VK_F8, KEYEVENTF_KEYUP)
    time.sleep(.2)
    print('second up', hook._physical_keys, hook._handled_keys)
finally:
    hook.close()
