#ifndef WATCHER_H
#define WATCHER_H

#include "nut_server.h"

// Sets 'ups.status' of the UPS from the signal file 'lb_timestamp' in the folder of the executable: once before the
// call returns, and then at each change in a thread of its own. That thread ends the process when a read of its events
// fails. The UPS must stay valid until the process ends. Returns 0 on success, nonzero on error.
int signal_watcher_start(nut_ups_t* ups);

#endif // WATCHER_H
