"""Кадры через Hikvision HCNetSDK (Windows и Linux 64-bit), по тем же данным, что и в iVMS-4200.
Всё из папки lib скачанного SDK (вместе с HCNetSDKCom) положите в папку hcnetsdk.
Проверка: python sdk.py 12 2 5 6    (номера камер)
"""
import ctypes, glob, json, os, sys
from ctypes import byref, c_char, c_int, c_ubyte, c_ushort
import cv2

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hcnetsdk")
WINDOWS = os.name == "nt"
_dll, _creds, _user, _info, _blocked = None, None, -1, None, False

class SdkPath(ctypes.Structure):
    _fields_ = [("path", c_char * 256), ("res", c_ubyte * 128)]

class JpegPara(ctypes.Structure):
    _fields_ = [("size", c_ushort), ("quality", c_ushort)]

def ask():
    """Настройки сервера из раздела "server" в config.json."""
    global _creds
    if not _creds:
        with open(os.path.join(os.path.dirname(DIR), "config.json"), encoding="utf-8-sig") as f:
            c = json.load(f)["server"]
        _creds = c["host"], int(c["port"]), c["user"], c["password"]

def _load():
    global _dll
    if _dll:
        return
    if not os.path.isdir(DIR):
        raise RuntimeError(f"нет папки {DIR} с библиотеками SDK")
    if WINDOWS:
        os.add_dll_directory(DIR)
        dll = ctypes.WinDLL(os.path.join(DIR, "HCNetSDK.dll"))
    else:
        dll = ctypes.CDLL(os.path.join(DIR, "libhcnetsdk.so"), mode=ctypes.RTLD_GLOBAL)
        # пути к OpenSSL из комплекта SDK
        for kind, name in ((3, "libcrypto.so"), (4, "libssl.so")):
            found = sorted(glob.glob(os.path.join(DIR, name + "*")))
            if found:
                dll.NET_DVR_SetSDKInitCfg(kind, ctypes.create_string_buffer(os.fsencode(found[-1]), 256))
    path = DIR.encode("mbcs") if WINDOWS else os.fsencode(DIR)
    dll.NET_DVR_SetSDKInitCfg(2, byref(SdkPath(path)))
    if not dll.NET_DVR_Init():
        raise RuntimeError("SDK не инициализировался")
    _dll = dll

def _login():
    global _user, _info, _blocked
    if _blocked:
        raise RuntimeError("вход отклонён, проверьте пароль и перезапустите программу")
    ask()
    _load()
    host, port, user, password = _creds
    info = ctypes.create_string_buffer(1024)  # NET_DVR_DEVICEINFO_V30 с запасом
    uid = _dll.NET_DVR_Login_V30(host.encode(), c_ushort(port), user.encode(),
                                 password.encode(), info)
    if uid < 0:
        code = _dll.NET_DVR_GetLastError()
        _blocked = code in (1, 153)  # неверный пароль или учётка заблокирована
        raise RuntimeError(f"ошибка входа SDK {code}")
    _user, _info = uid, info.raw

def grab(number):
    """number - номер камеры на регистраторе: D2 -> 2."""
    global _user
    if _user < 0:
        _login()
    analog, start, ip, start_ip = _info[52], _info[53], _info[55], _info[66]
    if ip and number > analog:
        channel = start_ip + number - 1   # IP-камеры регистратора (D1, D2, ...)
    else:
        channel = start + number - 1
    os.makedirs("frames", exist_ok=True)
    path = f"frames/sdk{number}.jpg"
    para = JpegPara(0xFF, 0)  # разрешение текущего потока, лучшее качество
    if not _dll.NET_DVR_CaptureJPEGPicture(c_int(_user), c_int(channel),
                                           byref(para), path.encode()):
        code = _dll.NET_DVR_GetLastError()
        _dll.NET_DVR_Logout(_user)
        _user = -1
        raise RuntimeError(f"ошибка снимка SDK {code}, канал {channel}")
    return cv2.imread(path)

if __name__ == "__main__":
    for arg in sys.argv[1:]:
        try:
            img = grab(int(arg))
            print(f"frames/sdk{arg}.jpg: {img.shape[1]}x{img.shape[0]}")
        except Exception as e:
            print(f"камера {arg}: {e}")
