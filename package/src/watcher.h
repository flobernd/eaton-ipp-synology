#ifndef WATCHER_H
#define WATCHER_H

#include "nut_server.h"

// Sets 'ups.status' of the UPS at each change of the signal file 'lb_timestamp' in the folder of the executable, in a
// thread of its own. That thread ends the process when it can no longer watch. The UPS must stay valid until the
// process ends. Returns 0 on success, nonzero on error.
int signal_watcher_start(nut_ups_t* ups);

#endif // WATCHER_H
