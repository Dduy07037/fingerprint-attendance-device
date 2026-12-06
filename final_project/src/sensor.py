"""Windows API boundary, adapted from the preserved elan_view_image.py.

Only enumeration, RAW capture, cancel, close and free are bound. There are no
Windows enrollment, identity, delete-template or maintenance API calls.
Capture runs in a child process: a broken driver cannot freeze the GUI forever.
"""
import ctypes as ct
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import numpy as np

# Winbio.h constants, matching the previously successful local RAW script.
WINBIO_TYPE_FINGERPRINT = 0x08
WINBIO_POOL_SYSTEM = 1
WINBIO_FLAG_RAW = 1
WINBIO_DATA_FLAG_RAW = 0x20


class SensorError(RuntimeError):
    pass


class BIRData(ct.Structure):
    _fields_ = [('Size',ct.c_uint32),('Offset',ct.c_uint32)]


class BIR(ct.Structure):
    _fields_ = [(n,BIRData) for n in ('HeaderBlock','StandardDataBlock','VendorDataBlock','SignatureBlock')]


class ANSIHeader(ct.Structure):
    _fields_ = [('RecordLength',ct.c_uint64),('FormatIdentifier',ct.c_uint32),('VersionNumber',ct.c_uint32)] + [(n,ct.c_uint16) for n in ('ProductOwner','ProductType','CaptureDeviceId','ImageAcquisitionLevel','HorizontalScanResolution','VerticalScanResolution','HorizontalImageResolution','VerticalImageResolution')] + [(n,ct.c_uint8) for n in ('ElementCount','ScaleUnits','PixelDepth','ImageCompressionAlg')] + [('Reserved',ct.c_uint16)]


class ANSIRecord(ct.Structure):
    _fields_ = [('BlockLength',ct.c_uint32),('Width',ct.c_uint16),('Height',ct.c_uint16)] + [(n,ct.c_uint8) for n in ('Position','CountOfViews','ViewNumber','ImageQuality','ImpressionType','Reserved')]


class Version(ct.Structure):
    _fields_ = [('Major',ct.c_uint32),('Minor',ct.c_uint32)]


class UnitSchema(ct.Structure):
    _fields_ = [(n,ct.c_uint32) for n in ('UnitId','PoolType','Factor','Subtype','Capabilities')] + [(n,ct.c_wchar*256) for n in ('DeviceInstanceId','Description','Manufacturer','Model','SerialNumber')] + [('Firmware',Version)]


def library():
    if os.name != 'nt':
        raise SensorError('WBF requires Windows')
    dll = ct.WinDLL('winbio.dll')
    specs = {
        'WinBioOpenSession':([ct.c_uint32,ct.c_uint32,ct.c_uint32,ct.POINTER(ct.c_uint32),ct.c_size_t,ct.c_void_p,ct.POINTER(ct.c_uint32)],ct.c_int32),
        'WinBioCaptureSample':([ct.c_uint32,ct.c_uint8,ct.c_uint8,ct.POINTER(ct.c_uint32),ct.POINTER(ct.c_void_p),ct.POINTER(ct.c_size_t),ct.POINTER(ct.c_uint32)],ct.c_int32),
        'WinBioCloseSession':([ct.c_uint32],ct.c_int32),
        'WinBioCancel':([ct.c_uint32],ct.c_int32),
        'WinBioFree':([ct.c_void_p],None),
        'WinBioEnumBiometricUnits':([ct.c_uint32,ct.POINTER(ct.POINTER(UnitSchema)),ct.POINTER(ct.c_size_t)],ct.c_int32),
    }
    for name,(args,result) in specs.items():
        getattr(dll,name).argtypes=args
        getattr(dll,name).restype=result
    return dll


def check(hr, operation):
    if hr != 0:
        raise SensorError(f'{operation}: HRESULT 0x{hr & 0xFFFFFFFF:08X}. RAW access may require an authorized elevated launch; do not change Windows security settings.')


def reject_message(detail):
    """WBF reject codes, as defined by Microsoft in winbio_types.h.

    Zero/unknown codes do not establish a placement or quality diagnosis.
    """
    messages={1:'Ngón đặt quá cao',2:'Ngón đặt quá thấp',3:'Ngón lệch trái',
              4:'Ngón lệch phải',5:'Di chuyển ngón quá nhanh',6:'Di chuyển ngón quá chậm',
              7:'Ảnh vân chất lượng thấp',8:'Ngón đặt quá nghiêng',
              9:'Vùng vân thu được quá ngắn',10:'Thiết bị không ghép được các lần thu'}
    return messages.get(detail,'Thiết bị không cung cấp nguyên nhân thu ảnh cụ thể')


def process_token_info():
    """Read this process's TokenElevation; never request or change privileges."""
    if os.name != 'nt':
        return {'is_elevated':None,'elevation_error':'Windows token information is unavailable on this platform'}
    token=ct.c_void_p()
    try:
        kernel=ct.WinDLL('kernel32',use_last_error=True)
        security=ct.WinDLL('advapi32',use_last_error=True)
        kernel.GetCurrentProcess.argtypes=[]
        kernel.GetCurrentProcess.restype=ct.c_void_p
        kernel.CloseHandle.argtypes=[ct.c_void_p]
        kernel.CloseHandle.restype=ct.c_int
        security.OpenProcessToken.argtypes=[ct.c_void_p,ct.c_uint32,ct.POINTER(ct.c_void_p)]
        security.OpenProcessToken.restype=ct.c_int
        security.GetTokenInformation.argtypes=[ct.c_void_p,ct.c_uint32,ct.c_void_p,ct.c_uint32,ct.POINTER(ct.c_uint32)]
        security.GetTokenInformation.restype=ct.c_int
        if not security.OpenProcessToken(kernel.GetCurrentProcess(),0x0008,ct.byref(token)):
            raise ct.WinError(ct.get_last_error())
        elevated,length=ct.c_uint32(),ct.c_uint32()
        if not security.GetTokenInformation(token,20,ct.byref(elevated),ct.sizeof(elevated),ct.byref(length)):
            raise ct.WinError(ct.get_last_error())
        return {'is_elevated':bool(elevated.value),'elevation_error':''}
    except (OSError,AttributeError) as exc:
        return {'is_elevated':None,'elevation_error':str(exc)}
    finally:
        if token.value:
            kernel.CloseHandle(token)


def readiness_message(hr,is_elevated):
    """Explain a RAW-session result without claiming a live capture succeeded."""
    code=hr & 0xFFFFFFFF
    if code==0:
        return ('RAW_SESSION_READY','Đã mở và đóng phiên RAW. Chưa thu ảnh hay kiểm tra khả năng so khớp.',
                'Khi bạn có mặt và đồng ý, chọn Thu ảnh hoặc Quét trong ứng dụng rồi đặt ngón theo hướng dẫn.')
    if code==0x80070005:
        if is_elevated is False:
            return ('NEEDS_ELEVATED_LAUNCH','Windows từ chối quyền RAW; tiến trình này chưa được chạy nâng quyền.',
                    'Nếu được phép, đóng ứng dụng rồi nhấp phải START_PROJECT.bat → Run as administrator. Dùng cùng tài khoản Windows; nếu vẫn lỗi, giữ nguyên mã lỗi, không đổi driver hoặc Windows Hello.')
        return ('RAW_ACCESS_DENIED','Windows vẫn từ chối quyền RAW. Kết quả này không xác định chính xác hạn chế quyền, chính sách hay driver.',
                'Giữ mã 0x80070005 để chẩn đoán. Không hạ bảo vệ cảm biến hoặc thay Windows Hello; chỉ tiếp tục thu khi quyền RAW hợp lệ.')
    if code==0x80004001:
        return ('RAW_UNSUPPORTED','Thiết bị hoặc driver không hỗ trợ thao tác RAW được yêu cầu.',
                'Giữ kết quả chẩn đoán và dừng thu ảnh; chưa thể xác nhận quét ELAN trong cấu hình hiện tại.')
    return ('RAW_UNAVAILABLE',f'Chưa mở được phiên RAW (HRESULT 0x{code:08X}).',
            'Kiểm tra bạn đang dùng trực tiếp laptop, đóng các cửa sổ đăng ký vân tay khác rồi kiểm tra lại. Không đổi driver hoặc cấu hình bảo mật.')


def diagnose():
    """Read-only enumeration and RAW open/close; never waits for a finger."""
    info={'units':[],'raw_open_hresult':None,'raw_close_hresult':None,
          'enumeration_hresult':None,'capture':'HUMAN INPUT REQUIRED',
          'capture_checked':False,'ready_for_capture':False,**process_token_info()}
    try:
        dll = library()
    except (OSError,SensorError) as exc:
        return {**info,'status':'WBF_UNAVAILABLE','reason':'Không tải được Windows Biometric Framework.',
                'human_action':'Kiểm tra trên laptop Windows có WBF và cảm biến ELAN; chưa bắt đầu thu ảnh khi WBF chưa sẵn sàng.','error':str(exc)}
    units, count = ct.POINTER(UnitSchema)(), ct.c_size_t()
    try:
        enum_hr=dll.WinBioEnumBiometricUnits(WINBIO_TYPE_FINGERPRINT,ct.byref(units),ct.byref(count))
        info['enumeration_hresult']=f'0x{enum_hr & 0xFFFFFFFF:08X}'
        if enum_hr!=0:
            return {**info,'status':'ENUMERATION_FAILED','reason':'Windows chưa liệt kê được cảm biến vân tay.',
                    'human_action':'Lưu mã lỗi rồi kiểm tra lại khi đang dùng trực tiếp laptop; không thay chính sách hoặc driver.'}
        if count.value and not units:
            return {**info,'status':'ENUMERATION_FAILED','reason':'WBF trả danh sách thiết bị không hợp lệ.',
                    'human_action':'Lưu chẩn đoán và dừng thu ảnh.'}
        info['units']=[{'unit_id':units[i].UnitId,'description':units[i].Description,'manufacturer':units[i].Manufacturer,
                        'model':units[i].Model,'capabilities':int(units[i].Capabilities)} for i in range(count.value)]
    finally:
        if units:
            dll.WinBioFree(units)
    if not info['units']:
        return {**info,'status':'NO_SENSOR','reason':'WBF không tìm thấy cảm biến vân tay.',
                'human_action':'Kiểm tra trên đúng laptop có ELAN; không cần đặt ngón khi chỉ chẩn đoán.'}
    session = ct.c_uint32()
    hr = dll.WinBioOpenSession(WINBIO_TYPE_FINGERPRINT,WINBIO_POOL_SYSTEM,WINBIO_FLAG_RAW,None,0,ct.c_void_p(1),ct.byref(session))
    info['raw_open_hresult']=f'0x{hr & 0xFFFFFFFF:08X}'
    if hr==0:
        close_hr=dll.WinBioCloseSession(session)
        info['raw_close_hresult']=f'0x{close_hr & 0xFFFFFFFF:08X}'
        if close_hr!=0:
            return {**info,'status':'SESSION_CLOSE_FAILED','reason':'Đã mở RAW nhưng WBF báo lỗi khi đóng phiên.',
                    'human_action':'Đóng ứng dụng và giữ mã lỗi; chưa bắt đầu thu ảnh trong phiên này.'}
    status,reason,action=readiness_message(hr,info['is_elevated'])
    return {**info,'status':status,'reason':reason,'human_action':action,'ready_for_capture':hr==0}


def parse_bir(blob):
    """Parse the native WBF ANSI-381 layout observed in the original project.

    This does not pretend to parse every packed or network ANSI-381 variant.
    """
    if len(blob) < ct.sizeof(BIR):
        raise SensorError('Truncated BIR')
    bir = BIR.from_buffer_copy(blob)
    for name,_ in BIR._fields_:
        part = getattr(bir,name)
        if part.Size and (part.Offset < ct.sizeof(BIR) or part.Offset+part.Size > len(blob)):
            raise SensorError('Invalid BIR bounds')
    b = bir.StandardDataBlock
    hs, rs = ct.sizeof(ANSIHeader), ct.sizeof(ANSIRecord)
    if b.Size < hs+rs:
        raise SensorError('Missing standard image block')
    h = ANSIHeader.from_buffer_copy(blob[b.Offset:b.Offset+hs])
    r = ANSIRecord.from_buffer_copy(blob[b.Offset+hs:b.Offset+hs+rs])
    if not (h.FormatIdentifier == 0x46495200 and h.ElementCount == 1 and h.PixelDepth == 8 and h.ImageCompressionAlg == 0 and r.Width == 80 and r.Height == 80 and r.BlockLength == rs+6400 and b.Size == hs+r.BlockLength):
        raise SensorError('Unsupported native ANSI-381 image; expected uncompressed 80x80 8-bit')
    start = b.Offset+hs+rs
    return np.frombuffer(blob[start:start+6400],dtype=np.uint8).reshape(80,80).copy()


def capture_native():
    dll = library()
    session, unit, reject = ct.c_uint32(), ct.c_uint32(), ct.c_uint32()
    sample, size = ct.c_void_p(), ct.c_size_t()
    check(dll.WinBioOpenSession(8,1,1,None,0,ct.c_void_p(1),ct.byref(session)), 'Open RAW')
    try:
        hr = dll.WinBioCaptureSample(session,0,0x20,ct.byref(unit),ct.byref(sample),ct.byref(size),ct.byref(reject))
        check(hr, f'Capture (reject detail {reject.value}; {reject_message(reject.value)})')
        if not sample.value or not 32 <= size.value <= 2_000_000:
            raise SensorError('Invalid sample allocation')
        return parse_bir(ct.string_at(sample,size.value))
    finally:
        if sample.value:
            dll.WinBioFree(sample)
        dll.WinBioCloseSession(session)


class ElanSensor:
    mode = 'REAL_ELAN_EXPERIMENTAL'

    def capture(self, cancel=None, timeout=25, prompt=''):
        if cancel is not None and cancel.is_set():
            raise SensorError('Capture cancelled')
        try:
            command=[sys.executable,str(Path(__file__).resolve()),'--worker']
            if prompt:command.extend(['--prompt',str(prompt)[:240]])
            proc = subprocess.Popen(command, stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError as exc:
            raise SensorError(f'Cannot start sensor capture process: {exc}') from exc
        deadline = time.monotonic()+timeout
        try:
            while True:
                if cancel is not None and cancel.is_set():
                    raise SensorError('Capture cancelled')
                if time.monotonic() >= deadline:
                    raise SensorError('Capture timeout: no image received')
                try:
                    out,err=proc.communicate(timeout=.05)
                    break
                except subprocess.TimeoutExpired:
                    continue
            if proc.returncode or len(out) != 6400:
                message=err.decode('utf-8',errors='replace').strip()[:1500] or f'Capture failed: worker exit {proc.returncode}; received {len(out)} of 6400 image bytes'
                if message.startswith('CAPTURE_CANCELLED:') and cancel is not None:
                    cancel.set()
                raise SensorError(message)
            return np.frombuffer(out,np.uint8).reshape(80,80).copy()
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.communicate()


def synthetic_image(seed=14):
    """Artificial non-biometric ridge pattern for SOFTWARE TESTS ONLY."""
    rng = np.random.default_rng(seed)
    y,x = np.mgrid[:80,:80]
    a,b,c = rng.uniform(.2,1.2),rng.uniform(.2,1.2),rng.uniform(-.008,.008)
    phase = a*x+b*y+c*(x-40)**2 + .003*(y-40)**2
    return np.clip(128+85*np.sin(phase)+rng.normal(0,3,(80,80)),0,255).astype(np.uint8)


class SyntheticSensor:
    mode = 'SIMULATION'

    def __init__(self, seed=14):
        self.seed = seed

    def capture(self, cancel=None, timeout=25, prompt=''):
        if cancel is not None and cancel.is_set():
            raise SensorError('Capture cancelled')
        return synthetic_image(self.seed)


if __name__ == '__main__':
    if hasattr(sys.stderr,'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        if '--worker' in sys.argv:
            from capture_prompt import run_capture_prompt
            prompt=sys.argv[sys.argv.index('--prompt')+1] if '--prompt' in sys.argv else ''
            sys.stdout.buffer.write(run_capture_prompt(capture_native,prompt=prompt).tobytes())
        else:
            import json
            print(json.dumps(diagnose(),ensure_ascii=False,indent=2))
    except Exception as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
