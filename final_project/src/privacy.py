"""Local administrator password and Windows current-user DPAPI protection."""
import ctypes as ct
import hashlib
import hmac
import os
import secrets


def password_record(password):
    if len(password) < 8:
        raise ValueError('Use at least 8 characters')
    salt = secrets.token_bytes(16)
    return salt.hex()+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),salt,300000).hex()


def check_password(password, record):
    salt, digest = record.split(':')
    actual = hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),300000).hex()
    return hmac.compare_digest(actual,digest)


class Blob(ct.Structure):
    _fields_ = [('size',ct.c_uint32),('data',ct.POINTER(ct.c_ubyte))]


def _dpapi(data, decrypt=False):
    if os.name != 'nt':
        raise RuntimeError('Real templates require Windows current-user DPAPI')
    buffer = (ct.c_ubyte*len(data)).from_buffer_copy(data)
    source, target = Blob(len(data),buffer), Blob()
    dll, kernel = ct.WinDLL('crypt32',use_last_error=True), ct.WinDLL('kernel32',use_last_error=True)
    kernel.LocalFree.argtypes=[ct.c_void_p]
    kernel.LocalFree.restype=ct.c_void_p
    fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    fn.argtypes=[ct.POINTER(Blob),ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_uint32,ct.POINTER(Blob)]
    fn.restype=ct.c_int
    if not fn(ct.byref(source),None,None,None,None,1,ct.byref(target)):
        raise ct.WinError(ct.get_last_error())
    try:
        return ct.string_at(target.data,target.size)
    finally:
        kernel.LocalFree(target.data)


def protect(data, mode):
    return b'SIM1'+data if mode == 'SIMULATION' else b'DPA1'+_dpapi(data)


def unprotect(data, mode):
    expected = b'SIM1' if mode == 'SIMULATION' else b'DPA1'
    if data[:4] != expected:
        raise ValueError('Template mode mismatch')
    return data[4:] if mode == 'SIMULATION' else _dpapi(data[4:],True)
