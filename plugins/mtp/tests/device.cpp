// Read-only hardware probe. Select by bus/address even when two devices
// have identical vendor/product IDs. Never restart camera services.
#include <libmtp.h>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    const std::string requested(argv[1]);
    LIBMTP_Init();
    LIBMTP_raw_device_t *raw = nullptr;
    int count = 0;
    const auto rc = LIBMTP_Detect_Raw_Devices(&raw, &count);
    std::unique_ptr<LIBMTP_raw_device_t, decltype(&free)> devices(raw, free);
    if (rc != LIBMTP_ERROR_NONE && rc != LIBMTP_ERROR_NO_DEVICE_ATTACHED) {
        std::fprintf(stderr, "MTP enumeration failed (%d)\n", int(rc));
        return 1;
    }
    for (int i = 0; i < count; ++i) {
        const auto address = std::to_string(raw[i].bus_location) + ":" + std::to_string(raw[i].devnum);
        if (requested == "--list") {
            std::puts(address.c_str());
            continue;
        }
        if (address != requested) continue;
        std::unique_ptr<LIBMTP_mtpdevice_t, decltype(&LIBMTP_Release_Device)> device(
            LIBMTP_Open_Raw_Device_Uncached(&raw[i]), LIBMTP_Release_Device);
        if (!device || LIBMTP_Get_Storage(device.get(), LIBMTP_STORAGE_SORTBY_NOTSORTED) != 0
                || !device->storage) {
            std::fputs("MTP storage unavailable. Unlock the device and enable file transfer.\n", stderr);
            return 1;
        }
        unsigned stores = 0;
        for (auto *s = device->storage; s; s = s->next) {
            if (s->MaxCapacity && s->FreeSpaceInBytes != UINT64_MAX && s->FreeSpaceInBytes > s->MaxCapacity)
                return 1;
            ++stores;
        }
        std::printf("MTP session opened, %u storage records checked\n", stores);
        return 0;
    }
    if (requested == "--list") return 0;
    std::fputs("Selected MTP device was not detected\n", stderr);
    return 1;
}
