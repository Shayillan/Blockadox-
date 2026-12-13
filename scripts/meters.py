import ctypes,subprocess,shutil,time
def sample(path):
    result={'free_gb':round(shutil.disk_usage(path).free/1e9,1),'time':time.time()}
    try:
        m=(ctypes.c_ulonglong*8)()
        m[0]=64
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            result['ram_mib']=(m[1]-m[2])//1048576
            result['total_mib']=m[1]//1048576
    except (AttributeError,OSError):pass
    try:
        result['gpu_mib']=int(subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],timeout=4,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).splitlines()[0])
    except (ValueError,IndexError,OSError,subprocess.SubprocessError):pass
    return result

