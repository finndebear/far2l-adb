#include "ThreadedWorkQueue.h"
#include "debug.h"
#include <unistd.h>
#include <stdio.h>
#include <stdexcept>

class ThreadedWorker : public Threaded
{
	ThreadedWorkQueue *_twq;

	virtual void *ThreadProc()
	{
		_twq->WorkerThreadProc();
		return nullptr;
	}

public:
	ThreadedWorker(ThreadedWorkQueue *twq) : _twq(twq)
	{
		if (!StartThread()) {
			throw std::runtime_error("StartThread failed");
		}
	}

	virtual ~ThreadedWorker()
	{
		WaitThread();
	}
};

ThreadedWorkQueue::OrderedItemsDestroyer::~OrderedItemsDestroyer()
{
	for (auto &slot : *this) {
		delete slot.item;
	}
}

ThreadedWorkQueue::ThreadedWorkQueue(size_t threads_count)
	:
	_threads_count(threads_count ? threads_count : BestThreadsCount())
{
}

ThreadedWorkQueue::~ThreadedWorkQueue()
{
	const size_t workers_count = _workers.size();
	if (workers_count != 0) {
		std::unique_lock<std::mutex> lock(_mtx);
		_stopping = true;
		_cond.notify_all();
	}
	_workers.clear(); // this also joins them
	ASSERT(_working == 0);

	for (auto &slot : _items)
		delete slot.item;
}

void ThreadedWorkQueue::WorkerThreadProc()
{
	std::unique_lock<std::mutex> lock(_mtx);
	while (true) {
		_cond.wait(lock, [&]{ return _stopping || _next != _items.end(); });
		if (_stopping) return;
		auto slot = _next++;
		++_working;
		lock.unlock();
		try {
			slot->item->WorkProc();
		} catch (const std::exception &e) {
			fprintf(stderr, "%s/WorkProc: %s\n", __FUNCTION__, e.what());
		}
		lock.lock();
		slot->done = true;
		--_working;
		_cond.notify_all();
	}
}

void ThreadedWorkQueue::Queue(IThreadedWorkItem *twi, size_t backlog_limit)
{
	if (backlog_limit == (size_t)-1) {
		backlog_limit = 2 * _threads_count;
	}

	OrderedItemsDestroyer oid;

	{
		std::unique_lock<std::mutex> lock(_mtx);
		FetchOrderedDoneItems(oid);
		if (_workers.size() < _threads_count && (_working == _workers.size() || _next != _items.end())) {
			try {
				_workers.emplace_back(this);
			} catch (const std::exception &e) {
				fprintf(stderr, "%s/WORKER: %s\n", __FUNCTION__, e.what());
			}
		}
		if (!_workers.empty()) {
			_items.push_back({twi});
			if (_next == _items.end()) _next = std::prev(_items.end());
			twi = nullptr;
			_cond.notify_one();
			while (_items.size() > backlog_limit) {
				_cond.wait(lock, [&]{ return _items.front().done; });
				FetchOrderedDoneItems(oid);
			}
		}
	}

	if (twi) {
		// no workers? fallback to synchronous processing
		try {
			twi->WorkProc();
		} catch (std::exception &e) {
			fprintf(stderr, "%s/WorkProc: %s", __FUNCTION__, e.what());
		}
		delete twi;
	}
}

void ThreadedWorkQueue::Finalize()
{
	OrderedItemsDestroyer oid;
	std::unique_lock<std::mutex> lock(_mtx);
	_cond.wait(lock, [&]{ return _next == _items.end() && _working == 0; });
	FetchOrderedDoneItems(oid);
}

void ThreadedWorkQueue::FetchOrderedDoneItems(OrderedItemsDestroyer &oid)
{
	while (!_items.empty() && _items.front().done)
		oid.splice(oid.end(), _items, _items.begin());
}

////////////////////////////////////////

ThreadedWorkQueuePtrScope::ThreadedWorkQueuePtrScope(std::unique_ptr<ThreadedWorkQueue> &pWQ)
	: _pWQ(pWQ)
{
	if (!_pWQ) {
		_inited = true;
		_pWQ.reset(new ThreadedWorkQueue);
	}
}

ThreadedWorkQueuePtrScope::~ThreadedWorkQueuePtrScope()
{
	try {
		_pWQ->Finalize();
	} catch (std::exception &e) {
		fprintf(stderr, "%s: %s\n", __FUNCTION__, e.what());
	}
	if (_inited) {
		_pWQ.reset();
	}
}

