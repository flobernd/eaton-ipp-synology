#ifndef NUT_HANDLER_H
#define NUT_HANDLER_H

#include <stdbool.h>

// Name of the file that 'bin/action.sh' creates at a shutdown, relative to the working directory.
#define LOW_BATTERY_FILE "lb_timestamp"

typedef struct nut_client
{
    int fd;
    bool has_username;
    bool has_password;
} nut_client_t;

// Handles one NUT protocol command line and modifies it. Returns false if the connection must be closed.
bool nut_handle_command(nut_client_t* client, char* line);

#endif // NUT_HANDLER_H
