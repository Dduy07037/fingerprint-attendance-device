"""Worker-owned focus window for system-pool WBF capture.

Microsoft documents that WinBioCaptureSample waits for the calling application
to have window focus. A detached, windowless RAW worker cannot provide that.
This module displays the worker's own window; it never requests elevated rights.
"""
import ctypes as ct
import os
import queue
import threading
if __package__:
    from .ui_tokens import COLORS,FONT_FAMILY
else:  # sensor.py --worker imports this module without a package.
    from ui_tokens import COLORS,FONT_FAMILY


class CapturePromptCancelled(RuntimeError):
    pass


def foreground_belongs_to_process():
    """Check focus without reading or changing any Windows security setting."""
    if os.name!='nt':
        return False
    try:
        user=ct.WinDLL('user32',use_last_error=True)
        user.GetForegroundWindow.argtypes=[]
        user.GetForegroundWindow.restype=ct.c_void_p
        user.GetWindowThreadProcessId.argtypes=[ct.c_void_p,ct.POINTER(ct.c_uint32)]
        user.GetWindowThreadProcessId.restype=ct.c_uint32
        window=user.GetForegroundWindow()
        if not window:
            return False
        pid=ct.c_uint32()
        user.GetWindowThreadProcessId(window,ct.byref(pid))
        return pid.value==os.getpid()
    except (OSError,AttributeError):
        return False


class CapturePromptController:
    """One capture per prompt; the native call never runs on the Tk thread."""
    def __init__(self,capture):
        self.capture=capture
        self.started=False
        self.cancelled=False
        self.results=queue.Queue()

    def start_when_focused(self,focused):
        if not focused or self.started or self.cancelled:
            return False
        self.started=True
        threading.Thread(target=self._capture,daemon=True).start()
        return True

    def _capture(self):
        if self.cancelled:
            return
        try:
            self.results.put(('ok',self.capture()))
        except Exception as exc:
            self.results.put(('error',exc))

    def take_result(self):
        try:
            return self.results.get_nowait()
        except queue.Empty:
            return None

    def cancel(self):
        self.cancelled=True


def run_capture_prompt(capture,*,preview=False,prompt=''):
    """Show a small Vietnamese window, return one image or raise the real error.

    No pixels or progress messages are printed. sensor.py writes exactly 6,400
    image bytes to stdout only after success. Parent cancellation/deadline kills
    this whole worker, including this window and the daemon capture thread.
    """
    import tkinter as tk
    from tkinter import ttk
    controller=CapturePromptController(capture)
    window=tk.Tk()
    preview_label='KIỂM THỬ GIAO DIỆN — KHÔNG ĐỌC ELAN'
    window.title(preview_label if preview else 'Thu vân tay – Fingerprint Attendance Device')
    background=COLORS['background']
    window.configure(bg=background)
    width,height=500,380 if preview or prompt else 320
    x=max(0,(window.winfo_screenwidth()-width)//2)
    y=max(0,(window.winfo_screenheight()-height)//2)
    window.geometry(f'{width}x{height}+{x}+{y}')
    window.minsize(width,height)
    style=ttk.Style(window)
    style.theme_use('clam')
    style.configure('Capture.Horizontal.TProgressbar',background=COLORS['primary'],
                    troughcolor=COLORS['elevated'],bordercolor=COLORS['elevated'],
                    lightcolor=COLORS['primary'],darkcolor=COLORS['primary'],thickness=5)
    style.configure('Capture.TButton',font=(FONT_FAMILY,11),background=COLORS['elevated'],
                    foreground=COLORS['text'],bordercolor=COLORS['control_border'],
                    focuscolor=COLORS['primary'],padding=(18,8))
    style.map('Capture.TButton',background=[('pressed',COLORS['glass']),('active',COLORS['highlight'])],
              foreground=[('disabled',COLORS['muted'])],bordercolor=[('focus',COLORS['primary'])])
    body=tk.Frame(window,bg=background,padx=25,pady=22)
    body.pack(fill='both',expand=True)
    tk.Label(body,text='Fingerprint Lab',font=(FONT_FAMILY,11,'bold'),bg=background,
             fg=COLORS['primary'],justify='left').pack(anchor='w',pady=(0,14))
    tk.Label(body,text=preview_label if preview else 'Đặt ngón lên cảm biến laptop',font=(FONT_FAMILY,17,'bold'),
             bg=background,fg=COLORS['text'],wraplength=440,justify='left').pack(anchor='w')
    if prompt:
        tk.Label(body,text=str(prompt)[:240],font=(FONT_FAMILY,11),bg=background,
                 fg=COLORS['secondary'],wraplength=440,justify='left').pack(anchor='w',pady=(10,0))
    if preview:
        tk.Label(body,text='Ảnh tổng hợp · Không gọi WBF',font=(FONT_FAMILY,11),bg=background,
                 fg=COLORS['warning'],wraplength=440,justify='left').pack(anchor='w',pady=(8,0))
    progress=ttk.Progressbar(body,mode='indeterminate',style='Capture.Horizontal.TProgressbar')
    progress.pack(fill='x',pady=(22,8))
    state=tk.StringVar(value='Chờ cửa sổ xem thử được chọn…' if preview else 'Chọn cửa sổ này để bắt đầu…')
    tk.Label(body,textvariable=state,font=(FONT_FAMILY,10),bg=background,fg=COLORS['secondary'],
             wraplength=440,justify='left').pack(anchor='w',pady=(0,12))
    outcome=[]
    timers={'poll':None,'focus':None}

    def cleanup():
        for name,timer in timers.items():
            if timer is not None:
                try:window.after_cancel(timer)
                except tk.TclError:pass
                timers[name]=None
        try:
            if progress.winfo_exists():progress.stop()
        except tk.TclError:
            pass

    def cancel():
        controller.cancel()
        cleanup()
        window.destroy()

    ttk.Button(body,text='Hủy',command=cancel,style='Capture.TButton').pack(anchor='w')
    window.protocol('WM_DELETE_WINDOW',cancel)

    def poll():
        timers['poll']=None
        if controller.start_when_focused(foreground_belongs_to_process()):
            progress.start(12)
            state.set('Đang xem thử · Không đọc ELAN' if preview else 'Đang thu ảnh…')
        result=controller.take_result()
        if result is not None:
            outcome.append(result)
            cleanup()
            window.destroy()
            return
        timers['poll']=window.after(60,poll)

    def request_focus():
        timers['focus']=None
        window.lift()
        window.focus_force()

    timers['focus']=window.after(80,request_focus)
    timers['poll']=window.after(120,poll)
    try:
        window.mainloop()
    finally:
        cleanup()
        try:
            window.destroy()
        except tk.TclError:
            pass
    if controller.cancelled or not outcome:
        raise CapturePromptCancelled('CAPTURE_CANCELLED: Người dùng đã hủy thu ảnh; không ghi điểm danh.')
    status,value=outcome[0]
    if status=='error':
        raise value
    return value
