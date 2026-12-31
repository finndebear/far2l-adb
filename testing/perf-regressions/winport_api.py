"""Probe the crash report's byte-count contract and POSIX scheduler errors."""
from common import check, section

crash = section('far2l/src/base/SafeMMap.cpp', 'std::vector<char> input_backtrace(', 'FDWriteStr(fd, " 👉 INPUT BACKTRACE')
check('Input trace retry on exact fit and scheduler errors', r'''
#include <cassert>
#include <cerrno>
#include <cstring>
#include <pthread.h>
#include <vector>
static int getError, setError, calls, applied;
static int minimum = 2, maximum = 10;

static int query(pthread_t, int *policy, struct sched_param *p)
{
    *policy = SCHED_OTHER;
    *p = {};
    return getError;
}

static int update(pthread_t, int policy, const struct sched_param *p)
{
    assert(policy == SCHED_OTHER);
    ++calls;
    applied = p->sched_priority;
    return setError;
}

#define pthread_getschedparam query
#define pthread_setschedparam update
#define sched_get_priority_min(policy) (minimum)
#define sched_get_priority_max(policy) (maximum)
#include "WinPort/src/APIThread.cpp"

static DWORD requested, reads;
DWORD WINPORT(ReadConsoleInputBacktrace)(HANDLE, CHAR *data, DWORD size) {
    assert(++reads <= 2);
    memset(data, 'f', size);
    data[std::min(size, requested) - 1] = 0;
    return requested;
}
void dump(DWORD n) {
    requested = n;
    reads = 0;
''' + crash + r'''
    assert(strlen(input_backtrace.data()) + 1 == n);
    assert(reads == (n > 4096 ? 2 : 1));
}
int main() {
    // The optional legacy FTP module uses both errors, also on Darwin.
#ifdef EBADE
    static_assert(ERROR_BAD_NET_RESP == EBADE);
#else
    static_assert(ERROR_BAD_NET_RESP == EPROTO);
#endif
#ifdef EBADRQC
    static_assert(ERROR_BAD_DRIVER_LEVEL == EBADRQC);
#else
    static_assert(ERROR_BAD_DRIVER_LEVEL == EINVAL);
#endif
    dump(1);
    dump(4096);
    dump(9001);
    errno = EIO;
    getError = EINVAL;
    assert(!WINPORT(SetThreadPriority)(THREAD_PRIORITY_IDLE) && !calls);
    assert(errno == EINVAL);
    getError = 0;
    minimum = -1;
    assert(!WINPORT(SetThreadPriority)(0) && !calls);
    minimum = 2;
    maximum = -1;
    assert(!WINPORT(SetThreadPriority)(0) && !calls);
    maximum = 10;

    errno = EIO;
    setError = EPERM;
    assert(!WINPORT(SetThreadPriority)(THREAD_PRIORITY_HIGHEST) && calls == 1);
    assert(errno == EPERM);
    setError = 0;
    assert(WINPORT(SetThreadPriority)(THREAD_PRIORITY_IDLE) && applied == 2);
    assert(WINPORT(SetThreadPriority)(THREAD_PRIORITY_HIGHEST) && applied == 10);
    assert(WINPORT(SetThreadPriority)(0) && applied == 6);
    assert(calls == 4);
}
''')
