#include "nut_handler.h"

#include <ctype.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define NUT_MAX_ARGS 16

// Synology expects a single UPS named "ups".
#define UPS_NAME        "ups"
#define UPS_DESCRIPTION "Eaton Intelligent Power Protector Relay"

static const struct ups_var
{
    const char* name;
    const char* value;
} ups_vars[] =
{
    { "battery.charge"        , "100.00" },
    { "battery.voltage"       ,  "52.00" },
    { "device.mfr"            , "EATON"  },
    { "device.model"          , UPS_DESCRIPTION },
    { "device.type"           , "ups"    },
    { "input.voltage"         , "230.00" },
    { "input.voltage.nominal" , "230.00" },
    { "output.voltage"        , "230.00" },
    { "output.voltage.nominal", "230.00" },
    { "ups.load"              , "50.00"  },
    { "ups.mfr"               , "EATON"  },
    { "ups.model"             , UPS_DESCRIPTION },
    { "ups.status"            , NULL     }, // Follows LOW_BATTERY_FILE.
    { "ups.type"              , "normal" }
};

#define UPS_VAR_COUNT (sizeof(ups_vars) / sizeof(ups_vars[0]))

static int split_args(char *command, char **argv, int max_args)
{
    int argc = 0;
    char *p = command;

    // Skip initial whitespaces.
    while (*p && isspace((unsigned char)*p))
    {
        ++p;
    }

    while (*p && argc < max_args)
    {
        if (*p == '"')
        {
            // Quoted token: copy into place, handling escapes.
            ++p; // consume opening quote.
            char *w = p;
            argv[argc++] = w;

            while (*p)
            {
                char c = *p++;
                if (c == '\\')
                {
                    char next = *p;
                    if (next == '"' || next == '\\')
                    {
                        *w++ = next;
                        ++p; // consume escaped char
                    }
                    else
                    {
                        // Keep backslash literally if not escaping '"' or '\'.
                        *w++ = '\\';
                    }
                }
                else if (c == '"')
                {
                    // End of quoted token
                    break;
                }
                else
                {
                    *w++ = c;
                }
            }

            *w = '\0';

            // After a quoted token, leave p at the character after the closing quote (if any).
            // Next loop will either start a new token or skip whitespace below.
        }
        else
        {
            // Unquoted token: don't copy, just terminate in place.
            argv[argc++] = p;
            while (*p && !isspace((unsigned char)*p))
            {
                ++p;
            }

            // If we stopped on whitespace, terminate token and advance past the first delimiter.
            if (*p)
            {
                *p++ = '\0';
            }
        }

        // Skip whitespace before next token.
        while (*p && isspace((unsigned char)*p))
        {
            ++p;
        }
    }

    return argc;
}

static bool send_line(int fd, const char* line)
{
    return dprintf(fd, "%s\n", line) > 0;
}

static const char* read_status(void)
{
    static atomic_bool last_low_battery;

    bool low_battery = access(LOW_BATTERY_FILE, F_OK) == 0;
    const char* status = low_battery ? "OB LB" : "OL";
    if (atomic_exchange(&last_low_battery, low_battery) != low_battery)
    {
        fprintf(stderr, "Changed ups.status to \"%s\"\n", status);
    }

    return status;
}

static bool send_var(int fd, const struct ups_var* var)
{
    const char* value = var->value ? var->value : read_status();

    return dprintf(fd, "VAR %s %s \"%s\"\n", UPS_NAME, var->name, value) > 0;
}

static bool handle_list_var(int fd)
{
    bool ok = send_line(fd, "BEGIN LIST VAR " UPS_NAME);
    for (size_t i = 0; ok && i < UPS_VAR_COUNT; ++i)
    {
        ok = send_var(fd, &ups_vars[i]);
    }

    return ok && send_line(fd, "END LIST VAR " UPS_NAME);
}

static bool handle_get_var(int fd, const char* name)
{
    for (size_t i = 0; i < UPS_VAR_COUNT; ++i)
    {
        if (strcmp(ups_vars[i].name, name) == 0)
        {
            return send_var(fd, &ups_vars[i]);
        }
    }

    return send_line(fd, "ERR VAR-NOT-SUPPORTED");
}

bool nut_handle_command(nut_client_t* client, char* line)
{
    int fd = client->fd;

    char* argv[NUT_MAX_ARGS];
    int argc = split_args(line, argv, NUT_MAX_ARGS);
    const char* cmd = argc > 0 ? argv[0] : "";
    const char* sub = argc > 1 ? argv[1] : "";

    if (strcmp(cmd, "STARTTLS") == 0)
    {
        return send_line(fd, "ERR FEATURE-NOT-SUPPORTED");
    }

    // The proxy accepts each user name and each password. DSM sends 'monuser' and 'secret'.
    if (strcmp(cmd, "USERNAME") == 0)
    {
        if (argc != 2)
        {
            return send_line(fd, "ERR INVALID-ARGUMENT");
        }

        const char* reply = client->has_username ? "ERR ALREADY-SET-USERNAME" : "OK";
        client->has_username = true;
        return send_line(fd, reply);
    }

    if (strcmp(cmd, "PASSWORD") == 0)
    {
        if (argc != 2)
        {
            return send_line(fd, "ERR INVALID-ARGUMENT");
        }

        if (!client->has_username)
        {
            return send_line(fd, "ERR USERNAME-REQUIRED");
        }

        const char* reply = client->has_password ? "ERR ALREADY-SET-PASSWORD" : "OK";
        client->has_password = true;
        return send_line(fd, reply);
    }

    if (strcmp(cmd, "LOGIN") == 0 || strcmp(cmd, "ATTACH") == 0)
    {
        if (argc != 2)
        {
            return send_line(fd, "ERR INVALID-ARGUMENT");
        }

        return send_line(fd, strcmp(argv[1], UPS_NAME) == 0 ? "OK" : "ERR UNKNOWN-UPS");
    }

    if (strcmp(cmd, "LOGOUT") == 0 || strcmp(cmd, "DETACH") == 0)
    {
        send_line(fd, "OK Goodbye");
        return false;
    }

    if (strcmp(cmd, "LIST") == 0 && strcmp(sub, "UPS") == 0)
    {
        return send_line(fd, "BEGIN LIST UPS\nUPS " UPS_NAME " \"" UPS_DESCRIPTION "\"\nEND LIST UPS");
    }

    bool list_var = strcmp(cmd, "LIST") == 0 && strcmp(sub, "VAR") == 0;
    bool get_var = strcmp(cmd, "GET") == 0 && strcmp(sub, "VAR") == 0;
    if (list_var || get_var)
    {
        if (argc != (list_var ? 3 : 4))
        {
            return send_line(fd, "ERR INVALID-ARGUMENT");
        }

        if (strcmp(argv[2], UPS_NAME) != 0)
        {
            return send_line(fd, "ERR UNKNOWN-UPS");
        }

        return list_var ? handle_list_var(fd) : handle_get_var(fd, argv[3]);
    }

    return send_line(fd, "ERR UNKNOWN-COMMAND");
}
