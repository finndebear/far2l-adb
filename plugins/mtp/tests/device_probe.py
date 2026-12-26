'''Run the actual hardware probe with two identical USB models and no physical access.'''
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'testing/perf-regressions'))
from common import check

probe = Path(__file__).with_name('device.cpp').read_text()
check('MTP exact selection, storage checks, errors and release', r'''
#include <cassert>
#include "plugins/mtp/libmtp/libmtp.h"
#define main probe
''' + probe.replace('#include <libmtp.h>', '') + r'''
#undef main
int mode, opens, releases;
LIBMTP_mtpdevice_t device{};
LIBMTP_devicestorage_t storage{};
void LIBMTP_Init(){}
LIBMTP_error_number_t LIBMTP_Detect_Raw_Devices(LIBMTP_raw_device_t** out,int* count){
    if(mode==1)return LIBMTP_ERROR_NO_DEVICE_ATTACHED;
    if(mode==2)return LIBMTP_ERROR_GENERAL;
    *count=2;
    *out=static_cast<LIBMTP_raw_device_t*>(calloc(2,sizeof(LIBMTP_raw_device_t)));
    for(unsigned i=0;i<2;++i){
        (*out)[i].bus_location=8;
        (*out)[i].devnum=i+3;
    }
    return LIBMTP_ERROR_NONE;
}
LIBMTP_mtpdevice_t* LIBMTP_Open_Raw_Device_Uncached(LIBMTP_raw_device_t* raw){
    assert(raw->bus_location==8 && raw->devnum==4);
    ++opens;
    return mode==3?nullptr:&device;
}
int LIBMTP_Get_Storage(LIBMTP_mtpdevice_t* dev,int){
    dev->storage=mode==4?nullptr:&storage;
    storage.MaxCapacity=4096;
    storage.FreeSpaceInBytes=mode==5?4097:mode==6?UINT64_MAX:32;
    return mode==7?-1:0;
}
void LIBMTP_Release_Device(LIBMTP_mtpdevice_t* dev){assert(dev==&device);++releases;}
int main(){
    char list[]="--list",missing[]="9:4",target[]="8:4";
    char* args[]={nullptr,list};
    assert(!probe(2,args));
    args[1]=missing;assert(probe(2,args) && !opens);
    args[1]=target;
    for(mode=0;mode<=7;++mode){
        assert((probe(2,args)==0)==(mode==0 || mode==6));
    }
    assert(opens==6 && releases==5);
}
''')
