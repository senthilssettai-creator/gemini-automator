import shutil, subprocess, os
class InputBackend:
    def __init__(self, kind, xdotool_path=None, ydotool_path=None, wtype_path=None):
        self.kind = kind
        self.xdotool = xdotool_path or shutil.which('xdotool')
        self.ydotool = ydotool_path or shutil.which('ydotool')
        self.wtype = wtype_path or shutil.which('wtype')
    @staticmethod
    def select_backend(prefer):
        if prefer == 'xdotool' and shutil.which('xdotool'):
            return InputBackend('xdotool')
        if prefer == 'ydotool' and shutil.which('ydotool'):
            return InputBackend('ydotool')
        if prefer == 'wtype' and shutil.which('wtype'):
            return InputBackend('wtype')
        if shutil.which('xdotool'):
            return InputBackend('xdotool')
        if shutil.which('ydotool') and shutil.which('wtype'):
            return InputBackend('wayland')
        return InputBackend('none')
    def keypress(self, key):
        if self.kind == 'xdotool' and self.xdotool:
            subprocess.run([self.xdotool, 'key', key])
        elif self.kind == 'wayland' and self.ydotool:
            subprocess.run([self.ydotool, 'keypress', key])
        else:
            raise RuntimeError('No input backend available to keypress')
    def type_text(self, text):
        if self.kind == 'xdotool' and self.xdotool:
            subprocess.run([self.xdotool, 'type', '--delay', '1', text])
        elif self.kind == 'wayland' and self.wtype:
            p = subprocess.Popen([self.wtype], stdin=subprocess.PIPE)
            p.communicate(input=text.encode())
        else:
            raise RuntimeError('No input backend available to type_text')
    def move_mouse(self, x, y):
        if self.kind == 'xdotool' and self.xdotool:
            subprocess.run([self.xdotool, 'mousemove', str(x), str(y)])
        elif self.kind == 'wayland' and shutil.which('ydotool'):
            subprocess.run(['ydotool', 'mousemove', str(x), str(y)])
        else:
            raise RuntimeError('No input backend available to move_mouse')
